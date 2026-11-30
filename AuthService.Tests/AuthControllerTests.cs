using System;
using System.Threading.Tasks;
using AuthService.API.Controllers;
using AuthService.Application.DTOs;
using AuthService.Application.Interfaces;
using FluentAssertions;
using Microsoft.AspNetCore.Mvc;
using Moq;
using System.Collections.Generic;
using NUnit.Framework;

namespace AuthService.Tests;

[TestFixture]
public class AuthControllerTests
{
    private readonly Mock<IAuthService> _authServiceMock;
    // AuthServiceImpl is a concrete class but we'll focus tests on endpoints using IAuthService
    private readonly AuthController _controller;

    public AuthControllerTests()
    {
        _authServiceMock = new Mock<IAuthService>();
        // Passing null for AuthServiceImpl as we'll only test endpoints relying on IAuthService here
        _controller = new AuthController(_authServiceMock.Object, null!);
    }

    [Test]
    public async Task Register_ValidParams_ReturnsOk()
    {
        // Arrange
        var dto = new RegisterDto { Email = "test@test.com", Password = "PassWord123!", FullName = "Test User" };
        var token = "token123";
        _authServiceMock.Setup(s => s.RegisterAsync(dto)).ReturnsAsync(token);

        // Act
        var result = await _controller.Register(dto);

        // Assert
        Assert.That(result, Is.TypeOf<OkObjectResult>());
        var okResult = (OkObjectResult)result;
        okResult.Value.Should().BeEquivalentTo(new { accessToken = token });
    }

    [Test]
    public async Task GetAllUsers_WhenCalled_ReturnsOk()
    {
        // Arrange
        var users = new List<UserResponseDto> { new UserResponseDto { Id = 1, Email = "test@test.com" } };
        _authServiceMock.Setup(s => s.GetAllUsersAsync()).ReturnsAsync(users);

        // Act
        var result = await _controller.GetAllUsers();

        // Assert
        Assert.That(result, Is.TypeOf<OkObjectResult>());
        var okResult = (OkObjectResult)result;
        okResult.Value.Should().BeEquivalentTo(users);
    }
}
