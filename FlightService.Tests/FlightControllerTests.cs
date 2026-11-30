using System;
using FlightService.Domain.Entities;
using System.Threading.Tasks;
using FlightService.API.Controllers;
using FlightService.Application.DTOs;
using FlightService.Application.Interfaces;
using FluentAssertions;
using Microsoft.AspNetCore.Mvc;
using Moq;
using System.Collections.Generic;
using NUnit.Framework;

namespace FlightService.Tests;

[TestFixture]
public class FlightControllerTests
{
    private readonly Mock<IFlightService> _flightServiceMock;
    private readonly FlightController _controller;

    public FlightControllerTests()
    {
        _flightServiceMock = new Mock<IFlightService>();
        _controller = new FlightController(_flightServiceMock.Object);
    }

    [Test]
    public async Task GetAll_WhenCalled_ReturnsOk()
    {
        // Arrange
        var flights = new List<Flight> { new Flight { Id = 1, FlightNumber = "FL123" } };
        _flightServiceMock.Setup(s => s.GetAllAsync()).ReturnsAsync(flights);

        // Act
        var result = await _controller.GetAll();

        // Assert
        Assert.That(result, Is.TypeOf<OkObjectResult>());
        var okResult = (OkObjectResult)result;
        okResult.Value.Should().BeEquivalentTo(flights);
    }
}
