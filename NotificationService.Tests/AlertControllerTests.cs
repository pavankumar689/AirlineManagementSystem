using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using FluentAssertions;
using NotificationService.API.Controllers;
using NotificationService.Infrastructure.Data;
using NotificationService.Domain.Entities;
using Microsoft.AspNetCore.Http;
using System.Collections.Generic;
using System.Security.Claims;
using NUnit.Framework;

namespace NotificationService.Tests;

[TestFixture]
public class AlertControllerTests
{
    private readonly NotificationDbContext _dbContext;
    private readonly AlertController _controller;

    public AlertControllerTests()
    {
        var options = new DbContextOptionsBuilder<NotificationDbContext>()
            .UseInMemoryDatabase(databaseName: Guid.NewGuid().ToString())
            .Options;

        _dbContext = new NotificationDbContext(options);

        _controller = new AlertController(_dbContext);

        // Mock HttpContext for Request.Headers
        var httpContext = new DefaultHttpContext();
        httpContext.Request.Headers["X-User-Id"] = "1";
        httpContext.Request.Headers["X-User-Email"] = "test@test.com";
        httpContext.Request.Headers["X-User-Name"] = "Test User";

        _controller.ControllerContext = new ControllerContext
        {
            HttpContext = httpContext
        };
    }

    [Test]
    public async Task GetMyAlerts_WhenCalled_ReturnsActiveAlerts()
    {
        // Arrange
        _dbContext.FlightAlerts.Add(new FlightAlert
        {
            Id = 1,
            PassengerId = 1,
            ScheduleId = 101,
            FlightNumber = "FL101",
            Origin = "JFK",
            Destination = "LHR",
            IsActive = true,
            DepartureTime = DateTime.UtcNow.AddDays(1)
        });
        await _dbContext.SaveChangesAsync();

        // Act
        var result = await _controller.GetMyAlerts();

        // Assert
        Assert.That(result, Is.TypeOf<OkObjectResult>());
        var okResult = (OkObjectResult)result;
        Assert.That(okResult.Value, Is.AssignableTo<List<FlightAlert>>());
        var list = (List<FlightAlert>)okResult.Value!;
        list.Should().HaveCount(1);
        list[0].FlightNumber.Should().Be("FL101");
    }

    [OneTimeTearDown]
    public void TearDown()
    {
        _dbContext.Dispose();
    }
}
