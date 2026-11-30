using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using RabbitMQ.Client;

namespace PaymentService.Infrastructure.Messaging;

public class RabbitMQPublisher : IDisposable
{
    private readonly ConnectionFactory _factory;
    private readonly ILogger<RabbitMQPublisher> _logger;

    public RabbitMQPublisher(IConfiguration config, ILogger<RabbitMQPublisher> logger)
    {
        _logger = logger;
        var uri = config["RabbitMQ:Uri"];
        if (!string.IsNullOrWhiteSpace(uri))
        {
            _factory = new ConnectionFactory
            {
                Uri = new Uri(uri),
                RequestedConnectionTimeout = TimeSpan.FromSeconds(3)
            };
        }
        else
        {
            var host = config["RabbitMQ:Host"] ?? "localhost";
            var user = config["RabbitMQ:UserName"] ?? "guest";
            var pass = config["RabbitMQ:Password"] ?? "guest";
            var vhost = config["RabbitMQ:VirtualHost"] ?? "/";
            _factory = new ConnectionFactory
            {
                HostName = host,
                UserName = user,
                Password = pass,
                VirtualHost = vhost,
                RequestedConnectionTimeout = TimeSpan.FromSeconds(3)
            };
        }
    }

    public async Task PublishAsync<T>(string queueName, T message)
    {
        try
        {
            using var connection = await _factory.CreateConnectionAsync();
            using var channel = await connection.CreateChannelAsync();

            await channel.QueueDeclareAsync(
                queue: queueName,
                durable: true,
                exclusive: false,
                autoDelete: false,
                arguments: null);

            var json = JsonSerializer.Serialize(message);
            var body = Encoding.UTF8.GetBytes(json);

            var properties = new BasicProperties
            {
                Persistent = true
            };

            await channel.BasicPublishAsync(
                exchange: string.Empty,
                routingKey: queueName,
                mandatory: false,
                basicProperties: properties,
                body: body);

            _logger.LogInformation("Published to {QueueName}: {Json}", queueName, json);
        }
        catch (Exception ex)
        {
            _logger.LogWarning("RabbitMQ unavailable. Failed to publish to {QueueName}: {Error}", queueName, ex.Message);
        }
    }

    public void Dispose()
    {
    }
}
