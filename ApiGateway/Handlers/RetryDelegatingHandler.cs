using System.Net;
using Polly;
using Polly.Retry;

namespace ApiGateway.Handlers;

/// <summary>
/// A Polly-powered Delegating Handler that intercepts all outgoing Ocelot traffic
/// and automatically retries the downstream microservice if it is temporarily offline.
/// </summary>
public class RetryDelegatingHandler : DelegatingHandler
{
    private readonly AsyncRetryPolicy<HttpResponseMessage> _retryPolicy;

    public RetryDelegatingHandler(ILogger<RetryDelegatingHandler> logger)
    {
        // Retry only on transient transport failures.
        // Retrying response status codes for POST requests can reuse consumed request bodies,
        // which can surface as false 502 errors in Ocelot.
        _retryPolicy = Policy<HttpResponseMessage>
            .Handle<HttpRequestException>()
            .WaitAndRetryAsync(3, retryAttempt => TimeSpan.FromSeconds(retryAttempt * 2),
                onRetry: (outcome, timespan, retryAttempt, context) =>
                {
                    var uri = outcome.Result?.RequestMessage?.RequestUri?.ToString() ?? "Unknown URI";
                    logger.LogWarning($"[POLLY] Downstream service {uri} did not respond. Retrying attempt {retryAttempt} in {timespan.TotalSeconds} seconds...");
                });
    }

    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        // Execute the HTTP Request wrapped inside the Polly Policy
        return _retryPolicy.ExecuteAsync(() => base.SendAsync(request, cancellationToken));
    }
}
