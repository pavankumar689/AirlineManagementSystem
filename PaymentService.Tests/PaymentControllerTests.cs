using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Moq;
using FluentAssertions;
using System.Collections.Generic;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using PaymentService.API.Controllers;
using PaymentService.Application.Interfaces;
using PaymentService.Infrastructure.Services;
using PaymentService.Application.DTOs;
using NUnit.Framework;

namespace PaymentService.Tests;

[TestFixture]
public class PaymentControllerTests
{
    private readonly Mock<IPaymentService> _paymentServiceMock;
    private readonly Mock<RazorpayService> _razorpayServiceMock;
    private readonly Mock<IConfiguration> _configMock;
    private readonly Mock<ILogger<PaymentController>> _loggerMock;
    private readonly PaymentController _controller;

    public PaymentControllerTests()
    {
        _paymentServiceMock = new Mock<IPaymentService>();
        
        // Mock Configuration
        _configMock = new Mock<IConfiguration>();
        _configMock.Setup(c => c["Services:BookingServiceUrl"]).Returns("http://localhost:5122");
        _configMock.Setup(c => c["Services:AuthServiceUrl"]).Returns("http://localhost:5228");
        _configMock.Setup(c => c["Razorpay:KeyId"]).Returns("dummy_key");
        _configMock.Setup(c => c["Razorpay:KeySecret"]).Returns("dummy_secret");

        _loggerMock = new Mock<ILogger<PaymentController>>();

        // RazorpayService requires IConfiguration but typically we can mock it here if its methods aren't too heavily sealed or use an interface. 
        // We will pass null! carefully if it's tricky, but RazorpayService constructor expects IConfiguration.
        _razorpayServiceMock = new Mock<RazorpayService>(_configMock.Object);

        _controller = new PaymentController(
            _paymentServiceMock.Object,
            _razorpayServiceMock.Object,
            _configMock.Object,
            _loggerMock.Object);
    }

    [Test]
    public async Task GetAll_WhenCalled_ReturnsOk()
    {
        // Arrange
        var payments = new List<PaymentResponseDto> { new PaymentResponseDto { Id = 1, BookingId = 123 } };
        _paymentServiceMock.Setup(s => s.GetAllPaymentsAsync()).ReturnsAsync(payments);

        // Act
        var result = await _controller.GetAll();

        // Assert
        Assert.That(result, Is.TypeOf<OkObjectResult>());
        var okResult = (OkObjectResult)result;
        okResult.Value.Should().BeEquivalentTo(payments);
    }
}
