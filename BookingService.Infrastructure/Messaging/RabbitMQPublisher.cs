using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using RabbitMQ.Client;

namespace BookingService.Infrastructure.Messaging;

public class RabbitMQPublisher : IDisposable
{
    private readonly IConnection _connection;
    private readonly IChannel _channel;

    public RabbitMQPublisher(IConfiguration config)
    {
        var host = config["RabbitMQ:Host"] ?? "localhost";
        var factory = new ConnectionFactory
        {
            HostName = host,
            UserName = "guest",
            Password = "guest"
        };

        _connection = factory.CreateConnectionAsync().GetAwaiter().GetResult();
        _channel = _connection.CreateChannelAsync().GetAwaiter().GetResult();
    }

    public async Task PublishAsync<T>(string queueName, T message)
    {
        // Declare queue — creates it if not exists
        await _channel.QueueDeclareAsync(
            queue: queueName,
            durable: true,      // queue survive RabbitMQ restart
            exclusive: false,   //queue is not restricted to single connection
            autoDelete: false,  //queue will not be deleted automatically
            arguments: null);   //In the arguments we can specify the ttl,Max Number of tasks in a queue,failed messages will go to dead letter queue

        var json = JsonSerializer.Serialize(message);
        var body = Encoding.UTF8.GetBytes(json);

        var properties = new BasicProperties
        {
            Persistent = true   // message survive RabbitMQ restart
        };

        await _channel.BasicPublishAsync(
            exchange: string.Empty,
            routingKey: queueName,
            mandatory: false, //If message can not be routed then message will be dropped
            basicProperties: properties,
            body: body);

        Console.WriteLine($"Published to {queueName}: {json}");
    }

    public void Dispose()
    {
        _channel?.CloseAsync();
        _connection?.CloseAsync();
    }
}
