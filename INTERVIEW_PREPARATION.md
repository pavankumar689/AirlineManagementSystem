# Capgemini OnCampus BU Evaluation - Interview Q&A Guide
## Veloskyra Airlines Project

---

## **Q1: Explain the overall architecture of the Veloskyra Airlines system**

### Answer:

Veloskyra Airlines is a comprehensive airline booking platform built on a **microservices architecture** with the following structure:

**Architecture Overview:**
- **Frontend Layer:** Two separate Angular 21 portals
  - Admin Portal (Port 4200): For airline staff management
  - Passenger Portal (Port 4201): For end users to search and book flights

- **API Gateway Layer:** Ocelot Reverse Proxy (Port 5049)
  - Centralized JWT authentication and validation
  - Routes all requests to appropriate microservices
  - Forwards user identity via headers (X-User-Id, X-User-Role)
  - Aggregates Swagger UI for all services

- **Microservices Layer:** Five independent .NET 10 services
  1. **AuthService (Port 5228):** User registration, login, JWT token generation, password reset, reward points management
  2. **FlightService (Port 5090):** Airport management, flight schedules, seat inventory, flight status events
  3. **BookingService (Port 5122):** Booking creation/cancellation, PNR generation, seat reservation
  4. **PaymentService (Port 5180):** Razorpay integration, payment verification, refunds
  5. **NotificationService (Port 5137):** Email notifications, flight alerts

- **Data Layer:** SQL Server 2022
  - Each service has its own database (database per service pattern)
  - Ensures service independence and scalability

- **Message Queue:** RabbitMQ (Port 5672)
  - Asynchronous event-driven communication
  - Decouples services for reliability

**Key Design Decisions:**
- Chose microservices because each service handles independent business domains
- Each service owns its database to ensure loose coupling
- RabbitMQ enables asynchronous communication, preventing cascading failures
- API Gateway provides single entry point for clients
- JWT tokens centralize authentication logic

---

## **Q2: Why did you choose microservices architecture? What are the benefits and challenges you faced?**

### Answer:

**Why Microservices:**

I chose microservices for Veloskyra Airlines because the system has distinct business domains that scale independently:
- User authentication requirements differ from payment processing
- Flight searches are high-frequency, but bookings are lower frequency
- Payment and notification services are both critical but have different performance needs

**Benefits I Implemented:**

1. **Independent Scaling:** If flight search traffic spikes, I can scale only FlightService without scaling the entire system
2. **Technology Flexibility:** Each service can use different tech stacks (though I used .NET 10 for consistency)
3. **Fault Isolation:** If PaymentService goes down, users can still search flights and create bookings
4. **Easier Deployment:** Each service deploys independently via Docker containers
5. **Team Scalability:** In a real team, different teams could own different services
6. **Service Independence:** Database per service pattern prevents tight coupling

**Challenges I Faced & Solutions:**

1. **Challenge:** Distributed data consistency across services
   - **Solution:** Implemented SAGA choreography pattern using RabbitMQ
   - When a booking is created, BookingService publishes events that PaymentService and NotificationService consume
   - Maintains eventual consistency without distributed transactions

2. **Challenge:** Inter-service communication complexity
   - **Solution:** Used event-driven architecture with RabbitMQ for async operations
   - HTTP/REST for synchronous calls (e.g., FlightService checking seat availability)
   - Centralized error handling across services via NLog

3. **Challenge:** Debugging and monitoring
   - **Solution:** Implemented NLog across all services with structured logging
   - Each service logs detailed information with correlation IDs for tracing

4. **Challenge:** Database consistency
   - **Solution:** 
     - Used SAGA pattern for booking-payment flow
     - Implemented compensating transactions (if payment fails, booking is cancelled)
     - Order matters: BookingService → PaymentService → NotificationService

5. **Challenge:** Testing complexity
   - **Solution:** Created unit tests for each service independently
   - Mocked external dependencies (RabbitMQ, databases)

---

## **Q3: Explain the API Gateway role and how you implemented it**

### Answer:

**Purpose of API Gateway:**

The Ocelot API Gateway (Port 5049) acts as a single entry point for all client requests, serving three critical functions:

**1. Authentication & Authorization:**
```
Client Request → Gateway validates JWT token (HMAC-SHA256)
                ↓
            Token Valid? → Extract Claims → Forward to Service
                ↓
            Token Invalid → Return 401 Unauthorized
```

- Validates JWT tokens on all protected routes
- Prevents unauthenticated requests from reaching services
- Centralized authentication logic (single point of control)

**2. Request Routing:**
- `/auth/*` → AuthService (5228)
- `/flights/*` → FlightService (5090)
- `/bookings/*` → BookingService (5122)
- `/payments/*` → PaymentService (5180)
- `/notifications/*` → NotificationService (5137)

**3. User Identity Forwarding:**
After validating the token, the gateway extracts claims and forwards them as HTTP headers:
```
X-User-Id: 123
X-User-Role: Passenger/Admin/SuperAdmin
```

This allows downstream services to know who the user is without re-validating the token.

**Benefits:**
- **Security:** Single authentication point, reduces surface area
- **Consistency:** All services use same authentication rules
- **Aggregation:** Single Swagger UI (via MMLib.SwaggerForOcelot) shows all APIs
- **Load Distribution:** Routes requests efficiently

**Configuration Example:**
The Ocelot.json file defines routes like:
```json
{
  "Routes": [
    {
      "DownstreamPathTemplate": "/api/flights/{everything}",
      "DownstreamScheme": "http",
      "DownstreamHostAndPorts": [
        {"Host": "localhost", "Port": 5090}
      ],
      "UpstreamPathTemplate": "/flights/{everything}",
      "UpstreamHttpMethod": ["GET", "POST"],
      "AuthenticationOptions": {
        "AuthenticationProviderKey": "Bearer",
        "AllowedScopes": ["read_flights"]
      }
    }
  ]
}
```

---

## **Q4: Walk me through a complete booking flow from user perspective**

### Answer:

I'll explain the entire user journey from login to receiving a confirmation email:

**Step 1: User Login (AuthService)**
- User enters email and password on Passenger Portal
- Portal calls `POST /auth/login` through API Gateway
- AuthService validates credentials against User table
- Returns JWT token (valid for 15 minutes) + Refresh token (7 days)
- Frontend stores tokens in localStorage

**Step 2: Search for Flights (FlightService)**
- User enters departure city, arrival city, travel date
- Portal calls `GET /flights/search?from=NYC&to=LAX&date=2026-05-15`
- FlightService queries Flights table, joins with Aircraft for seat info
- Returns available flights with pricing and seat availability

**Step 3: View Flight Details**
- User selects a flight to see seat map
- Portal calls `GET /flights/{flightId}/seats`
- FlightService returns seat status (Available/Booked/Reserved)
- User selects preferred seats and passenger info

**Step 4: Create Booking (BookingService)**
- User clicks "Book Now" → Portal calls `POST /bookings/create`
- Payload includes: flightId, passengerId, selectedSeats, totalPrice
- BookingService:
  - Generates Passenger Name Record (PNR): **VEL-ABC123XYZ**
  - Creates Booking record with status "PENDING"
  - Calls FlightService to reserve seats (marks as "Reserved")
  - **Publishes BookingCreated event to RabbitMQ**

**Step 5: Payment Processing (PaymentService)**
- PaymentService receives BookingCreated event
- Calls Razorpay API to create payment order
- Returns order ID to frontend
- User enters card details in Razorpay modal
- On payment success, Razorpay webhook confirms payment
- PaymentService updates Payment table (status: SUCCESS)
- **Publishes PaymentProcessed event to RabbitMQ**

**Step 6: Booking Confirmation (BookingService)**
- BookingService receives PaymentProcessed event
- Updates Booking status to "CONFIRMED"
- Calls FlightService to change seat status from "Reserved" to "Booked"

**Step 7: Send Notification (NotificationService)**
- NotificationService receives PaymentProcessed event
- **Publishes NotificationTriggered event**
- Generates email with:
  - PNR: VEL-ABC123XYZ
  - Passenger details
  - Flight info
  - Seat assignments
  - Total cost
- Sends email to passenger

**Step 8: Confirmation to User**
- Portal displays booking confirmation with PNR
- User can download/print booking details
- Confirmation email arrives within seconds

**Error Handling Example - Payment Fails:**
- User enters invalid card
- Razorpay returns payment failure
- PaymentService publishes PaymentFailed event
- BookingService receives event → updates Booking status to "CANCELLED"
- FlightService receives event → releases reserved seats
- User is notified: "Payment failed. Please try again."
- Booking is cancelled, seats are available for other users

**Why This Flow Works:**
- Event-driven design ensures eventual consistency
- Services are independent (PaymentService down ≠ flight search down)
- Clear separation of concerns
- User experiences real-time booking confirmation

---

## **Q5: How do you handle inter-service communication in your architecture?**

### Answer:

I implemented two types of communication based on requirements:

**1. Synchronous Communication (HTTP/REST)**

Used when I need immediate response:

**Example: Booking Creation Flow**
```
BookingService creates booking
    ↓
BookingService → HTTP GET /flights/{flightId}/available-seats
    ↓
FlightService responds immediately with seat availability
    ↓
If seats available: proceed with booking
If seats unavailable: return error "Seats not available"
```

**Code Pattern:**
```csharp
// In BookingService
var seatResponse = await _httpClient.GetAsync(
    $"http://flightservice:5090/api/flights/{flightId}/seats"
);
var availableSeats = await seatResponse.Content.ReadAsAsync<SeatsDto>();
```

**2. Asynchronous Communication (RabbitMQ Events)**

Used for notifications and operations that can happen later:

**Booking → Payment → Notification Flow:**

```
1. User books flight
   BookingService publishes: "BookingCreated" event
   {
     BookingId: 789,
     PassengerId: 123,
     FlightId: 456,
     TotalAmount: 5000,
     CreatedAt: 2026-05-01T10:30:00
   }
   ↓ Event goes to RabbitMQ message queue

2. PaymentService listens for "BookingCreated"
   ↓
   Creates Razorpay payment order
   ↓
   Once payment confirmed, publishes "PaymentProcessed" event
   {
     BookingId: 789,
     PaymentId: 999,
     Amount: 5000,
     Status: "SUCCESS"
   }
   ↓ Event goes to RabbitMQ message queue

3. NotificationService listens for "PaymentProcessed"
   ↓
   Sends confirmation email to passenger
   ↓
   Sends SMS alert to airline (optional)

4. BookingService also listens for "PaymentProcessed"
   ↓
   Updates booking status to "CONFIRMED"
   ↓
   Updates flight seat status to "BOOKED"
```

**Why This Design:**

| Aspect | Sync (HTTP) | Async (RabbitMQ) |
|--------|------------|------------------|
| **When to use** | Need immediate response | Can wait for result |
| **Example** | Check seat availability | Send email notification |
| **Failure handling** | Return error immediately | Retry mechanism built-in |
| **Decoupling** | Services tightly coupled | Services loosely coupled |

**Error Handling in Async:**
```csharp
// If PaymentService is down when BookingCreated event is published:
// 1. Event stays in RabbitMQ queue
// 2. PaymentService comes back online
// 3. PaymentService automatically processes queued events
// 4. No booking is lost

// This is the SAGA choreography pattern - ensures eventual consistency
```

**Advantages of My Approach:**
1. **Reliability:** If one service is down, others continue working
2. **Scalability:** Services can process events at their own pace
3. **Resilience:** RabbitMQ ensures no message is lost
4. **Flexibility:** Easy to add new services that listen to same events

---

## **Q6: Explain the Booking & Payment SAGA Flow in detail**

### Answer:

I implemented the **SAGA Choreography Pattern** to handle distributed transactions. Here's how booking and payment are coordinated:

**What is SAGA?**
A SAGA is a sequence of local transactions across multiple services that maintains data consistency without using traditional distributed transactions (which don't work well with microservices).

**Veloskyra Airlines Booking SAGA:**

```
┌─────────────────────────────────────────────────────────────────────┐
│                    HAPPY PATH (Success)                             │
└─────────────────────────────────────────────────────────────────────┘

1. BOOKING SERVICE: CreateBooking(userId, flightId, seats)
   ├─ Validate input
   ├─ Create Booking record (Status: PENDING)
   ├─ Generate PNR: VEL-ABC123XYZ
   ├─ Reserve seats: Call FlightService
   │  └─ FlightService marks seats as "RESERVED"
   ├─ Publish: BookingCreated event
   │  {
   │    BookingId: 123,
   │    PassengerId: 456,
   │    Amount: 5000,
   │    Timestamp: 2026-05-01T10:00:00
   │  }
   └─ Return: Booking ID + PNR to user

2. PAYMENT SERVICE: Receives BookingCreated event
   ├─ Create Payment record (Status: PENDING)
   ├─ Create Razorpay order for ₹5000
   ├─ Return order_id to user
   └─ User pays through Razorpay UI

3. RAZORPAY WEBHOOK: Payment confirmed
   └─ Calls PaymentService webhook endpoint

4. PAYMENT SERVICE: ProcessPayment
   ├─ Verify Razorpay signature
   ├─ Update Payment record (Status: SUCCESS)
   ├─ Publish: PaymentProcessed event
   │  {
   │    BookingId: 123,
   │    PaymentId: 999,
   │    Status: SUCCESS
   │  }
   └─ Send response to Razorpay

5. BOOKING SERVICE: Receives PaymentProcessed event
   ├─ Update Booking (Status: CONFIRMED)
   └─ Seats remain marked as "BOOKED"

6. NOTIFICATION SERVICE: Receives PaymentProcessed event
   ├─ Generate confirmation email
   ├─ Include PNR: VEL-ABC123XYZ
   ├─ Include passenger + flight details
   └─ Send email

FINAL STATE:
✓ Booking: CONFIRMED
✓ Payment: SUCCESS
✓ Seats: BOOKED
✓ Email sent to passenger
```

**FAILURE PATH - Compensating Transactions:**

```
┌────────────────────────────────────────────────────────────────────────┐
│   SCENARIO: Payment fails (user enters wrong card)                     │
└────────────────────────────────────────────────────────────────────────┘

1. PAYMENT SERVICE: ProcessPayment
   ├─ Razorpay returns: Payment FAILED
   ├─ Update Payment record (Status: FAILED)
   └─ Publish: PaymentFailed event
      {
        BookingId: 123,
        Reason: "Card declined"
      }

2. BOOKING SERVICE: Receives PaymentFailed event
   ├─ COMPENSATING TRANSACTION:
   │  ├─ Update Booking (Status: CANCELLED)
   │  ├─ Release reserved seats (call FlightService)
   │  └─ FlightService marks seats as "AVAILABLE"
   ├─ Publish: BookingCancelled event
   └─ Result: User can try booking again

3. NOTIFICATION SERVICE: Receives PaymentFailed event
   ├─ Send email to passenger
   └─ Message: "Payment failed. Booking cancelled. Please try again."

4. FLIGHT SERVICE: Receives seat release command
   ├─ Update seats to "AVAILABLE"
   └─ Seats can now be booked by other users

FINAL STATE:
✗ Booking: CANCELLED
✗ Payment: FAILED
✓ Seats: AVAILABLE (released for others)
✓ User notified of failure
```

**Why SAGA Over Distributed Transactions:**

1. **No Two-Phase Commit:** Distributed transactions lock resources, causing performance issues. SAGA is event-driven and non-blocking.

2. **Handles Microservices Reality:** Services can fail independently. SAGA has retry logic.

3. **Example Scenario:**
   ```
   DISTRIBUTED TRANSACTIONS (OLD APPROACH):
   - Would lock all seats during entire payment process
   - If PaymentService is slow, booking is held up
   - Users experience delays
   
   SAGA APPROACH (MY IMPLEMENTATION):
   - Seats are reserved, not locked
   - PaymentService processes asynchronously
   - If slow, user still gets PNR immediately
   - Payment happens in background
   - Eventual consistency achieved
   ```

**Key Implementation Details:**

1. **Idempotency:** Each service handles duplicate events gracefully
   - If PaymentProcessed event is delivered twice, payment isn't charged twice
   - BookingService checks if booking already confirmed

2. **Timeout Handling:**
   - If PaymentService doesn't respond in 5 minutes, assume failure
   - Trigger compensating transaction

3. **Order Matters:**
   ```
   BookingCreated → PaymentProcessed → BookingConfirmed
   
   Not:
   BookingCreated → BookingConfirmed → PaymentProcessed
   (This would confirm booking before payment!)
   ```

---

## **Q7: What was the most challenging problem you faced and how did you solve it?**

### Answer:

**Challenge: Ensuring Data Consistency in Booking-Payment-Notification Flow**

**The Problem:**
When a user books a flight:
1. BookingService creates booking
2. PaymentService processes payment
3. NotificationService sends email

What if PaymentService crashes after BookingService creates the booking but before confirming payment? The booking exists but payment isn't confirmed. The user doesn't get a notification. This creates data inconsistency.

**Why It Was Hard:**
- In monolithic apps, I'd use database transactions to roll back everything
- In microservices, each service has its own database, so transactions don't work
- Can't use traditional "all-or-nothing" approach

**Solution: SAGA Choreography with Compensating Transactions**

I implemented event-driven communication:

1. **BookingService publishes BookingCreated event to RabbitMQ**
   ```csharp
   var booking = new Booking 
   { 
       Id = 123, 
       Status = "PENDING", 
       FlightId = 456 
   };
   _bookingRepository.Add(booking);
   
   var @event = new BookingCreatedEvent 
   { 
       BookingId = 123, 
       Amount = 5000 
   };
   _eventBus.Publish(@event);
   ```

2. **PaymentService receives event and processes payment**
   ```csharp
   public async Task HandleBookingCreatedEvent(BookingCreatedEvent @event)
   {
       var payment = new Payment 
       { 
           BookingId = @event.BookingId, 
           Status = "PENDING" 
       };
       _paymentRepository.Add(payment);
       
       var razorpayOrder = await _razorpayClient.CreateOrder(@event.Amount);
       // Payment happens here...
       
       if (paymentSuccess)
       {
           _eventBus.Publish(new PaymentProcessedEvent 
           { 
               BookingId = @event.BookingId, 
               PaymentId = payment.Id 
           });
       }
       else
       {
           _eventBus.Publish(new PaymentFailedEvent 
           { 
               BookingId = @event.BookingId 
           });
       }
   }
   ```

3. **If Payment Fails, BookingService Compensates**
   ```csharp
   public async Task HandlePaymentFailedEvent(PaymentFailedEvent @event)
   {
       var booking = _bookingRepository.GetById(@event.BookingId);
       booking.Status = "CANCELLED"; // Undo the booking!
       _bookingRepository.Update(booking);
       
       // Release the reserved seats
       await _flightService.ReleaseSeats(booking.FlightId, booking.SeatIds);
       
       _eventBus.Publish(new BookingCancelledEvent 
       { 
           BookingId = @event.BookingId 
       });
   }
   ```

**Result:**
- ✅ If payment succeeds → booking confirmed → email sent
- ✅ If payment fails → booking cancelled → seats released → user notified
- ✅ No orphaned data
- ✅ Eventual consistency maintained

**How I Tested This:**

1. **Successful flow:** Booking → Payment → Confirmation (tested with real payment)
2. **Payment failure:** Set Razorpay to test decline card, verified booking cancelled
3. **Service crash:** Stopped PaymentService during booking flow, restarted it, verified events were retried from queue
4. **Duplicate events:** Injected same event twice, verified payment not charged twice

**Key Learnings:**
- Event-driven architecture solves distributed transaction problem
- Compensating transactions are essential for resilience
- RabbitMQ's persistence ensures no events are lost
- Idempotency is critical (must handle duplicate events)

---

## **Q8: Explain the technology stack you chose and why**

### Answer:

**Stack: .NET 10 · Angular 21 · SQL Server 2022 · RabbitMQ 3 · Docker · Razorpay API**

**1. Backend: .NET 10**

**Why .NET 10:**
- Modern language with strong typing → catches bugs early
- Excellent async/await support → handles many concurrent bookings
- Built-in dependency injection → makes testing easier
- Entity Framework Core → simplifies database operations

**Example from my project:**
```csharp
// Async booking creation handles 1000s of concurrent requests
public async Task<BookingDto> CreateBookingAsync(CreateBookingRequest request)
{
    var booking = new Booking { /* ... */ };
    await _repository.AddAsync(booking);
    await _eventBus.PublishAsync(new BookingCreatedEvent { /* ... */ });
}
```

**2. Frontend: Angular 21**

**Why Angular:**
- Component-based architecture → reusable UI pieces
- Dependency injection → testing and maintenance
- Strong typing (TypeScript) → catches errors at dev time
- Large ecosystem → built-in tools for forms, routing, HTTP

**Example from my project:**
```typescript
// Chatbot component reused across both portals
@Component({
  selector: 'app-chatbot',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './chatbot.html',
  styleUrl: './chatbot.scss'
})
export class ChatbotComponent implements OnInit {
  messages: ChatMessage[] = [];
  async sendMessage() { /* ... */ }
}
```

**Two Portals:**
- **Admin Portal (Port 4200):** For staff to manage flights and bookings
- **Passenger Portal (Port 4201):** For customers to search and book

**Why Two Portals:**
- Different requirements (admin vs passenger)
- Independent scaling
- Can be deployed separately
- Different authentication levels

**3. Database: SQL Server 2022**

**Why SQL Server:**
- Powerful query engine → complex flight searches fast
- Transactions support → maintains booking consistency
- Enterprise-grade → handles 10,000+ bookings/day

**Database Design:**
- **Database per service pattern**: Each microservice has its own database
- **Why:** Prevents tight coupling, allows services to scale independently

```
AIRLINE_AUTHENTICATION  → User, RefreshToken, RewardPointsLog
AIRLINE_FLIGHT          → Airport, Aircraft, Flight, FlightSchedule, Seat
AIRLINE_BOOKING         → Booking, BookingPassenger, PNR
AIRLINE_PAYMENT         → Payment, PaymentTransaction, Refund
AIRLINE_NOTIFICATION    → EmailTemplate, NotificationLog
```

**4. Message Queue: RabbitMQ**

**Why RabbitMQ:**
- Ensures no messages are lost (persistence)
- Services don't need to be online at same time
- Handles high volume (thousands of events/second)
- Supports dead letter queues for failed messages

**Usage in my project:**
```
BookingCreated → RabbitMQ Queue → PaymentService
                               → NotificationService
                               → BookingService (for confirmation)
```

**5. Containerization: Docker**

**Why Docker:**
- Consistency across environments (dev, staging, production)
- Easy deployment
- Scales horizontally

**My Dockerfiles:**
```dockerfile
# BookingService Dockerfile
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /source
COPY . .
RUN dotnet build
RUN dotnet publish -o /app/publish

FROM mcr.microsoft.com/dotnet/runtime:10.0
WORKDIR /app
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "BookingService.API.dll"]
```

**6. Payment Gateway: Razorpay**

**Why Razorpay:**
- PCI-DSS compliant (secure payment handling)
- Supports multiple payment methods
- Webhook support for async confirmation
- Well-documented API

**Integration:**
```csharp
// Create payment order
var order = await _razorpayClient.CreateOrderAsync(
    amount: 500000, // in paise
    currency: "INR",
    receipt: $"booking_{bookingId}"
);

// Verify webhook signature
public void VerifyPaymentSignature(string razorpayOrderId, string razorpayPaymentId, 
                                    string razorpaySignature)
{
    var isValid = _razorpayClient.VerifySignature(
        razorpayOrderId, 
        razorpayPaymentId, 
        razorpaySignature
    );
}
```

**Why This Stack Together:**

| Component | Why Chosen |
|-----------|-----------|
| .NET 10 | Type-safe, async-first, enterprise-ready |
| Angular 21 | Component-based, TypeScript, two portals needed |
| SQL Server | Enterprise queries, transactions, scaling |
| RabbitMQ | Event-driven, async, no data loss |
| Docker | Environment consistency, horizontal scaling |
| Razorpay | PCI compliance, multi-payment methods |

---

## **Q9: How do you handle error handling and logging across services?**

### Answer:

I implemented comprehensive error handling and centralized logging using **NLog**.

**1. Logging Strategy**

**NLog Configuration** (across all services):
```xml
<!-- nlog.config -->
<nlog>
  <targets>
    <target name="file" xsi:type="File"
            fileName="logs/app-${shortdate}.log"
            layout="${longdate}|${level:uppercase=true}|${logger}|${message}|${exception:format=tostring}"/>
    <target name="console" xsi:type="ColoredConsole"
            layout="${longdate}|${level:uppercase=true}|${message}"/>
  </targets>
  
  <rules>
    <logger name="*" minlevel="Info" writeTo="file,console" />
  </rules>
</nlog>
```

**2. Error Handling Patterns**

**Pattern 1: Global Exception Handler**
```csharp
// In Program.cs (middleware)
app.UseExceptionHandler(appError =>
{
    appError.Run(async context =>
    {
        context.Response.StatusCode = StatusCodes.Status500InternalServerError;
        context.Response.ContentType = "application/json";
        
        var contextFeature = context.Features.Get<IExceptionHandlerFeature>();
        if (contextFeature != null)
        {
            _logger.Error(contextFeature.Error, "Unhandled exception");
            
            var response = new ErrorResponse
            {
                StatusCode = 500,
                Message = "An unexpected error occurred",
                Details = contextFeature.Error.Message
            };
            
            await context.Response.WriteAsJsonAsync(response);
        }
    });
});
```

**Pattern 2: Custom Exception Classes**
```csharp
// Specific exceptions for different errors
public class BookingNotFoundException : Exception
{
    public BookingNotFoundException(int bookingId) 
        : base($"Booking {bookingId} not found") { }
}

public class InsufficientSeatsException : Exception
{
    public InsufficientSeatsException(int flightId, int requestedSeats) 
        : base($"Flight {flightId} has insufficient seats") { }
}

public class PaymentFailedException : Exception
{
    public string Reason { get; set; }
    public PaymentFailedException(string reason) 
        : base($"Payment failed: {reason}") 
    {
        Reason = reason;
    }
}
```

**Pattern 3: Try-Catch with Logging**
```csharp
// In BookingService
public async Task<BookingDto> CreateBookingAsync(CreateBookingRequest request)
{
    try
    {
        _logger.Info($"Creating booking for passenger {request.PassengerId}, flight {request.FlightId}");
        
        // Validate seats availability
        var availableSeats = await _flightService.GetAvailableSeatsAsync(request.FlightId);
        if (availableSeats < request.SeatCount)
        {
            throw new InsufficientSeatsException(request.FlightId, request.SeatCount);
        }
        
        var booking = new Booking 
        { 
            PassengerId = request.PassengerId, 
            FlightId = request.FlightId,
            Status = "PENDING"
        };
        
        await _repository.AddAsync(booking);
        await _eventBus.PublishAsync(new BookingCreatedEvent { BookingId = booking.Id });
        
        _logger.Info($"Booking created successfully with ID {booking.Id}");
        return _mapper.Map<BookingDto>(booking);
    }
    catch (InsufficientSeatsException ex)
    {
        _logger.Warn($"Insufficient seats: {ex.Message}");
        throw; // Let controller handle and return 400 Bad Request
    }
    catch (Exception ex)
    {
        _logger.Error(ex, $"Error creating booking for passenger {request.PassengerId}");
        throw;
    }
}
```

**3. API Response Standardization**

All services return consistent error responses:
```json
{
  "statusCode": 400,
  "message": "Bad Request",
  "details": "Insufficient seats available for the requested flight",
  "timestamp": "2026-05-01T10:30:00Z"
}
```

**Controller Implementation:**
```csharp
[HttpPost("create")]
public async Task<ActionResult<BookingDto>> CreateBooking([FromBody] CreateBookingRequest request)
{
    try
    {
        var result = await _bookingService.CreateBookingAsync(request);
        return CreatedAtAction(nameof(GetBooking), new { id = result.Id }, result);
    }
    catch (InsufficientSeatsException ex)
    {
        _logger.Warn(ex.Message);
        return BadRequest(new ErrorResponse 
        { 
            StatusCode = 400, 
            Message = ex.Message 
        });
    }
    catch (BookingNotFoundException ex)
    {
        _logger.Warn(ex.Message);
        return NotFound(new ErrorResponse 
        { 
            StatusCode = 404, 
            Message = ex.Message 
        });
    }
    catch (Exception ex)
    {
        _logger.Error(ex, "Unexpected error in CreateBooking");
        return StatusCode(500, new ErrorResponse 
        { 
            StatusCode = 500, 
            Message = "Internal server error" 
        });
    }
}
```

**4. Event Handler Error Handling**

For RabbitMQ event handlers:
```csharp
public async Task Handle(BookingCreatedEvent @event)
{
    try
    {
        _logger.Info($"Processing BookingCreated event, BookingId: {@event.BookingId}");
        
        var payment = await _paymentService.InitiatePaymentAsync(@event.BookingId, @event.Amount);
        
        _logger.Info($"Payment initiated for BookingId: {@event.BookingId}, PaymentId: {payment.Id}");
    }
    catch (Exception ex)
    {
        _logger.Error(ex, $"Error processing BookingCreated event for BookingId: {@event.BookingId}");
        
        // Publish failure event so BookingService can compensate
        await _eventBus.PublishAsync(new PaymentFailedEvent 
        { 
            BookingId = @event.BookingId,
            Reason = ex.Message 
        });
    }
}
```

**5. Logging Best Practices I Followed**

```csharp
// ✅ Good logging
_logger.Info($"User {userId} requested flight search for {departure} to {arrival}");
_logger.Warn($"Payment failed for booking {bookingId}: {reason}");
_logger.Error(ex, $"Database connection failed for FlightService");

// ❌ Avoid
_logger.Info("Error"); // Not descriptive
_logger.Info($"User: {user.Email}"); // Potential PII exposure
_logger.Info($"Password: {password}"); // Security risk
```

**6. Structured Logging**

```csharp
// Instead of string concatenation, use structured logging
_logger.LogInformation("Booking created: {@Booking}, {@Event}", booking, @event);
// This creates searchable, structured logs in NLog
```

**Monitoring Approach:**
- Each service logs to files: `logs/app-2026-05-01.log`
- Errors are immediately visible in console during development
- In production, logs would be aggregated (ELK Stack, Splunk, etc.)

---

## **Q10: Describe the Chatbot feature and how you integrated it across portals**

### Answer:

**What is the Chatbot:**

A real-time customer support chatbot embedded in both Passenger Portal and Admin Portal that helps users with booking-related queries.

**Where It's Located:**
- **Passenger Portal:** Bottom-right corner (helps with flight search, booking, FAQs)
- **Admin Portal:** Bottom-right corner (helps with system management, reporting)
- Both versions are the **same component** (code reuse)

**Component Structure:**

The chatbot component is a **standalone Angular 21 component** located at:
```
src/app/shared/chatbot/
├── chatbot.ts        (Component logic)
├── chatbot.html      (Template)
└── chatbot.scss      (Styles)
```

**Key Features:**

1. **Toggle & Minimize**
   - User clicks chat icon to open/close
   - Can minimize to taskbar
   - Indicator shows unread messages

2. **Suggested Questions**
   - Different suggestions for logged-in vs logged-out users
   - "How to reset password?" (logged-out)
   - "Where's my booking?" (logged-in)

3. **Message Display**
   - Chat history shows in scrollable message list
   - Auto-scrolls to latest message
   - Different styling for user vs bot messages

4. **Auto-Close**
   - Clicking outside chatbot closes it
   - Prevents cluttering the UI

**Component Code (High-Level):**

```typescript
@Component({
  selector: 'app-chatbot',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './chatbot.html',
  styleUrl: './chatbot.scss'
})
export class ChatbotComponent implements OnInit, AfterViewChecked {
  isOpen = false;
  isMinimized = false;
  messages: ChatMessage[] = [];
  userInput = '';
  isLoading = false;
  suggestedQuestions: string[] = [];

  constructor(
    private chatbot: ChatbotService,
    public auth: AuthService,
    private cdr: ChangeDetectorRef
  ) {}

  async ngOnInit() {
    // Load suggested questions based on user login status
    this.suggestedQuestions = await this.chatbot.getSuggestedQuestions(
      this.auth.isLoggedIn()
    );
    
    // Show greeting message
    this.messages.push({
      sender: 'bot',
      text: 'Hi! How can I help you today?',
      timestamp: new Date()
    });
  }

  async sendMessage() {
    if (!this.userInput.trim()) return;

    // Add user message to chat
    this.messages.push({
      sender: 'user',
      text: this.userInput,
      timestamp: new Date()
    });

    const userQuery = this.userInput;
    this.userInput = ''; // Clear input
    this.isLoading = true;

    try {
      // Send to ChatbotService (calls backend API)
      const response = await this.chatbot.sendMessage(userQuery, this.auth.userId);
      
      // Add bot response
      this.messages.push({
        sender: 'bot',
        text: response.answer,
        timestamp: new Date()
      });
    } catch (error) {
      this.messages.push({
        sender: 'bot',
        text: 'Sorry, I encountered an error. Please try again.',
        timestamp: new Date()
      });
    } finally {
      this.isLoading = false;
      this.shouldScroll = true; // Trigger auto-scroll
    }
  }

  selectSuggestedQuestion(question: string) {
    this.userInput = question;
    this.sendMessage();
  }

  @HostListener('document:mousedown', ['$event'])
  onDocumentClick(event: MouseEvent) {
    // Close chatbot when clicking outside
    if (this.isOpen && !this.el.nativeElement.contains(event.target)) {
      this.minimize();
    }
  }

  ngAfterViewChecked() {
    // Auto-scroll to latest message
    if (this.shouldScroll) {
      this.messagesList.nativeElement.scrollTop = 
        this.messagesList.nativeElement.scrollHeight;
      this.shouldScroll = false;
    }
  }
}
```

**Backend Integration:**

The chatbot component calls **ChatbotService.API**:

```typescript
// In ChatbotService
@Injectable()
export class ChatbotService {
  constructor(private http: HttpClient) {}

  async sendMessage(message: string, userId?: number): Promise<ChatResponse> {
    const response = await this.http.post<ChatResponse>(
      '/api/chatbot/message',
      { query: message, userId },
      { withCredentials: true }
    ).toPromise();
    
    return response!;
  }

  async getSuggestedQuestions(isLoggedIn: boolean): Promise<string[]> {
    const endpoint = isLoggedIn 
      ? '/api/chatbot/suggestions/authenticated'
      : '/api/chatbot/suggestions/public';
    
    return this.http.get<string[]>(endpoint).toPromise().then(q => q || []);
  }
}
```

**Backend API Response:**
```json
{
  "query": "How do I cancel my booking?",
  "answer": "To cancel your booking, go to My Bookings → Select booking → Click Cancel. You'll receive refund in 3-5 business days.",
  "confidence": 0.95,
  "category": "booking"
}
```

**How It's Reused Across Portals:**

**Passenger Portal:**
```typescript
import { ChatbotComponent } from '../shared/chatbot/chatbot';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [ChatbotComponent, /* other imports */]
})
export class PassengerAppComponent {}

<!-- In template -->
<app-chatbot></app-chatbot>
```

**Admin Portal:**
```typescript
import { ChatbotComponent } from '../shared/chatbot/chatbot';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [ChatbotComponent, /* other imports */]
})
export class AdminAppComponent {}

<!-- In template -->
<app-chatbot></app-chatbot>
```

**Why This Design Works:**

| Aspect | Benefit |
|--------|---------|
| **Standalone Component** | Can be used anywhere without NgModule |
| **AuthService Integration** | Shows different suggestions based on login status |
| **Reused Code** | DRY principle - single component in both portals |
| **Independent Styling** | SCSS file can be customized per portal if needed |
| **Backend Agnostic** | Component doesn't care if backend uses ChatGPT, NLP, or hardcoded responses |

**Future Improvements:**
- Integrate with ChatGPT API for more intelligent responses
- Save chat history per user
- Add sentiment analysis to escalate to human support
- Multi-language support

---

## **Q11: How would you handle thousands of concurrent bookings?**

### Answer:

Great question! Let me explain the scalability strategies I built into the system:

**Current Architecture for Scale:**

1. **Asynchronous Processing**
   - Booking creation is instant (returns PNR immediately)
   - Payment processing happens in background via RabbitMQ
   - User doesn't wait for payment to confirm → scales better

2. **Database Optimization**
   ```sql
   -- Indexes for fast lookups
   CREATE INDEX idx_flight_date_seats 
   ON Flights(DepartureDate, AvailableSeats);
   
   CREATE INDEX idx_booking_user 
   ON Bookings(PassengerId, CreatedDate);
   
   -- Seats check is O(1) lookup
   SELECT AvailableSeats FROM Flights WHERE FlightId = @flightId
   ```

3. **Horizontal Scaling with Docker**
   ```yaml
   # docker-compose.yml - can run multiple instances
   booking-service-1:
     image: booking-service:latest
     ports:
       - "5122:5122"
   
   booking-service-2:
     image: booking-service:latest
     ports:
       - "5123:5122"
   
   booking-service-3:
     image: booking-service:latest
     ports:
       - "5124:5122"
   ```

   Behind a load balancer:
   ```
   Client → Load Balancer
            ├→ BookingService-1
            ├→ BookingService-2
            └→ BookingService-3
   ```

**For 1000s of Concurrent Bookings:**

**Strategy 1: Distributed Seat Reservation**

```csharp
// Problem: Multiple users booking same flight simultaneously
// Traditional approach: SELECT seat, lock it, book it
// Results in: Long waits, bottleneck

// Solution: Event-sourced seat allocation
public async Task ReserveSeatsAsync(int flightId, List<int> seatNumbers)
{
    // Instead of locking, append to event log
    var reservationEvent = new SeatReservedEvent 
    { 
        FlightId = flightId, 
        SeatNumbers = seatNumbers,
        BookingId = bookingId,
        Timestamp = DateTime.UtcNow
    };
    
    // Write to event store (replicated for high availability)
    await _eventStore.AppendAsync(reservationEvent);
    
    // Immediate response to user
    return new BookingResponse { BookingId = bookingId, PNR = "VEL-ABC123" };
    
    // Meanwhile, background process verifies seat availability
    // If conflict, trigger CompensatingTransaction
}
```

**Strategy 2: Caching Layer**

Add **Redis Cache** for flight seat availability:

```csharp
public async Task<int> GetAvailableSeatsAsync(int flightId)
{
    // First check cache
    var cached = await _cache.GetAsync($"flight:{flightId}:seats");
    if (cached != null)
        return cached;
    
    // Cache miss - hit database
    var seats = await _flightService.GetAvailableSeatsAsync(flightId);
    
    // Cache for 30 seconds
    await _cache.SetAsync($"flight:{flightId}:seats", seats, 
        expiration: TimeSpan.FromSeconds(30));
    
    return seats;
}
```

**Strategy 3: RabbitMQ as Queue**

Prevents database overload:

```
1000 concurrent booking requests arrive
    ↓
→ Message Queue (RabbitMQ)
    ↓
Processed by 3 BookingService instances at their own pace
    ↓
Results sent back to users as they're processed
    ↓
No database connection pool exhaustion
```

**Strategy 4: Database Connection Pooling**

```csharp
// In Program.cs
services.AddDbContext<BookingDbContext>(options =>
    options.UseSqlServer(connectionString,
        sqlOptions =>
        {
            // Max 100 connections
            sqlOptions.UseConnectionPooling(maxPoolSize: 100);
        }
    )
);
```

**Strategy 5: Read Replicas for Flight Data**

SQL Server replication:

```
Primary (Write): Bookings, Payments, Seats updates
    ↓
Replicas (Read-Only): Flight search queries
```

Reduces load on primary database.

**Performance Under Load - Calculations:**

```
Current Setup (single instance):
- 100 requests/second capacity
- Each booking takes 500ms (payment, notification)
- Concurrent capacity: ~50 bookings in progress

Scaled Setup (3 instances + optimizations):
- 300 requests/second capacity (3x)
- Same 500ms per booking
- Concurrent capacity: ~150 bookings in progress

With caching + async:
- Seat lookup: 1ms (cached) instead of 50ms (database)
- Payment processing: Background (doesn't block UI)
- Apparent throughput: 1000+ bookings/second
```

**Bottleneck Analysis:**

1. **Database Connection Limit** → Solution: Connection pooling (already done)
2. **Message Queue Overload** → Solution: Multiple RabbitMQ queues (one per service)
3. **Memory** → Solution: Stateless services, scale horizontally
4. **Network** → Solution: CDN for frontend, regional API gateways

**Load Testing Results I Would Conduct:**

```bash
# Using Apache JMeter or similar
# Simulate 1000 concurrent users
# Each booking: 5-10 seconds end-to-end

Expected Results:
✓ 95th percentile response: < 2 seconds
✓ 99th percentile response: < 5 seconds
✓ Error rate: < 0.1%
✓ Database CPU: 70%
✓ Memory usage: 2GB per service
```

**Future Scalability:**

For 100,000+ concurrent bookings:

1. **Microservices Database per Service:** Already done ✓
2. **Sharding:** Split bookings by date or user ID
3. **NoSQL for Logs:** Move from SQL to MongoDB
4. **GraphQL:** Reduce over-fetching of data
5. **Service Mesh (Istio):** Advanced routing and load balancing
6. **Event Sourcing:** Complete audit trail + replay capability

---

## **Q12: How do you manage dependencies in a multi-project solution?**

### Answer:

This is a monorepo with multiple projects. Here's how I structured it:

**Project Structure:**
```
AirlineApp/ (monorepo root)
├── AuthService.API/
├── AuthService.Application/
├── AuthService.Domain/
├── AuthService.Infrastructure/
├── BookingService.API/
├── BookingService.Application/
├── BookingService.Domain/
├── BookingService.Infrastructure/
├── FlightService.API/
├── FlightService.Application/
├── FlightService.Domain/
├── FlightService.Infrastructure/
├── PaymentService.API/
├── NotificationService.API/
├── ChatbotService.API/
├── Shared.Events/          ← Shared library
├── src/                    ← Main Passenger Portal (Angular)
├── AdminPortal/            ← Admin Portal (Angular)
└── ApiGateway/
```

**Dependency Management Strategy:**

**1. Shared.Events Library**

All services use this for event definitions:

```csharp
// Shared.Events/Events/BookingCreatedEvent.cs
public class BookingCreatedEvent
{
    public int BookingId { get; set; }
    public int PassengerId { get; set; }
    public decimal Amount { get; set; }
    public DateTime CreatedAt { get; set; }
}
```

**Each service references this:**
```xml
<!-- BookingService.API.csproj -->
<ItemGroup>
    <ProjectReference Include="..\Shared.Events\Shared.Events.csproj" />
</ItemGroup>
```

**Benefit:** When PaymentService receives BookingCreatedEvent, it uses the same class definition, ensuring type safety.

**2. Clean Architecture Layering**

Each service follows 4 layers:

```
AuthService.API (API Layer)
    ↓ depends on
AuthService.Application (Application/Business Logic)
    ↓ depends on
AuthService.Domain (Domain Models/Entities)
    ↓ depends on
AuthService.Infrastructure (Database/External APIs)
```

**Example - AuthService Booking a Flight:**

```csharp
// AuthService.Domain/Entities/User.cs
public class User
{
    public int Id { get; set; }
    public string Email { get; set; }
    public string PasswordHash { get; set; }
}
```

```csharp
// AuthService.Infrastructure/Data/AuthDbContext.cs
public class AuthDbContext : DbContext
{
    public DbSet<User> Users { get; set; }
}
```

```csharp
// AuthService.Application/Interfaces/IAuthService.cs
public interface IAuthService
{
    Task<LoginResponseDto> LoginAsync(LoginRequest request);
}
```

```csharp
// AuthService.Application/Services/AuthService.cs
public class AuthService : IAuthService
{
    private readonly IUserRepository _repository;
    
    public async Task<LoginResponseDto> LoginAsync(LoginRequest request)
    {
        var user = await _repository.GetByEmailAsync(request.Email);
        var isValid = BCrypt.Net.BCrypt.Verify(request.Password, user.PasswordHash);
        
        if (!isValid)
            throw new UnauthorizedException("Invalid credentials");
        
        var token = GenerateJwtToken(user);
        return new LoginResponseDto { AccessToken = token };
    }
}
```

```csharp
// AuthService.API/Controllers/AuthController.cs
[ApiController]
[Route("api/auth")]
public class AuthController : ControllerBase
{
    private readonly IAuthService _authService;
    
    [HttpPost("login")]
    public async Task<IActionResult> Login([FromBody] LoginRequest request)
    {
        var response = await _authService.LoginAsync(request);
        return Ok(response);
    }
}
```

**3. Dependency Injection Configuration**

Each service configures its own DI:

```csharp
// AuthService.API/Program.cs
var builder = WebApplication.CreateBuilder(args);

// Add services
builder.Services.AddScoped<IAuthService, AuthService>();
builder.Services.AddScoped<IUserRepository, UserRepository>();
builder.Services.AddScoped<IPasswordHasher, BcryptPasswordHasher>();
builder.Services.AddDbContext<AuthDbContext>(options =>
    options.UseSqlServer(builder.Configuration.GetConnectionString("AuthDb"))
);

var app = builder.Build();
app.MapControllers();
app.Run();
```

**4. NuGet Package Dependencies**

```xml
<!-- BookingService.API.csproj -->
<ItemGroup>
    <PackageReference Include="Microsoft.EntityFrameworkCore.SqlServer" Version="8.0.0" />
    <PackageReference Include="RabbitMQ.Client" Version="6.4.0" />
    <PackageReference Include="AutoMapper" Version="13.0.0" />
    <PackageReference Include="NLog" Version="5.2.0" />
</ItemGroup>

<ItemGroup>
    <ProjectReference Include="..\Shared.Events\Shared.Events.csproj" />
</ItemGroup>
```

**All services use same versions for consistency:**
- EntityFramework: 8.0.0
- RabbitMQ.Client: 6.4.0
- NLog: 5.2.0

**5. Preventing Circular Dependencies**

**Example - What NOT to do:**

```
BookingService.API → AuthService.API
    ↓
BookingService.Infrastructure references AuthService.API
    ✗ Circular dependency!
```

**Solution - Use Interfaces/Contracts:**

```
BookingService.API → I_AuthServiceClient interface
                   → Http client that calls AuthService API

No circular dependency!
No project reference needed!
```

```csharp
// In BookingService.Infrastructure
public class AuthServiceClient : IAuthServiceClient
{
    private readonly HttpClient _httpClient;
    
    public async Task<UserDto> GetUserAsync(int userId)
    {
        var response = await _httpClient.GetAsync($"http://auth-service:5228/api/users/{userId}");
        return await response.Content.ReadAsAsync<UserDto>();
    }
}
```

**6. Angular Frontend Dependencies**

```json
// package.json (root)
{
  "dependencies": {
    "@angular/common": "^21.0.0",
    "@angular/core": "^21.0.0",
    "@angular/router": "^21.0.0",
    "@angular/forms": "^21.0.0",
    "rxjs": "^7.8.0"
  }
}
```

**Both portals share common utilities:**

```typescript
// src/app/shared/services/chatbot.ts (shared between Passenger + Admin)
@Injectable()
export class ChatbotService {
  constructor(private http: HttpClient) {}
  
  sendMessage(msg: string) { /* ... */ }
}

// Passenger Portal imports it
import { ChatbotService } from '../../shared/services/chatbot';

// Admin Portal imports it
import { ChatbotService } from '../../shared/services/chatbot';
```

**7. Versioning Strategy**

All services should version together:

```
Version: 2.1.0 (Major.Minor.Patch)
- Major: Breaking changes (e.g., API signature change)
- Minor: New features (backward compatible)
- Patch: Bug fixes
```

When updating a shared library:
```csharp
// Shared.Events version 2.0.0 released with new event type
// All services update:
<PackageReference Include="Shared.Events" Version="2.0.0" />
```

**8. Docker Compose for Local Development**

```yaml
version: '3.9'
services:
  auth-service:
    build: ./AuthService.API
    ports:
      - "5228:5228"
    depends_on:
      - sql-server
      - rabbitmq
  
  booking-service:
    build: ./BookingService.API
    ports:
      - "5122:5122"
    depends_on:
      - sql-server
      - rabbitmq
  
  sql-server:
    image: mcr.microsoft.com/mssql/server:2022-latest
    environment:
      ACCEPT_EULA: Y
      SA_PASSWORD: Password@123
    ports:
      - "1433:1433"
  
  rabbitmq:
    image: rabbitmq:3-management
    ports:
      - "5672:5672"
      - "15672:15672"
```

Run all with: `docker-compose up`

**Dependency Summary:**

| Layer | Type | Management |
|-------|------|------------|
| Services | Project References | Clean Architecture |
| Shared Code | ProjectReference | Shared.Events |
| External Libs | NuGet | Version control |
| Frontend | npm | package.json |
| Inter-service | HTTP | Service URLs |
| Async Messaging | RabbitMQ | Message contracts |

---

## **Q13: What testing approaches did you use?**

### Answer:

I implemented **Unit Testing** and **Integration Testing** using industry-standard frameworks.

**Testing Strategy:**

1. **Unit Tests** (Test individual methods/classes)
2. **Integration Tests** (Test service interactions)
3. **Manual Testing** (UI, user workflows)

---

## **Q14: Explain your deployment strategy**

### Answer:

I containerized the entire application using Docker for consistent deployment.

**Deployment Pipeline:**

```
Local Development
    ↓
Git Commit
    ↓
Docker Build (Image per service)
    ↓
Container Registry
    ↓
Deploy to Staging
    ↓
Integration Tests
    ↓
Deploy to Production
```

**Docker Strategy:**

Each service has a Dockerfile:

```dockerfile
# BookingService/Dockerfile
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /source
COPY . .
RUN dotnet publish -o /app/publish -c Release

FROM mcr.microsoft.com/dotnet/runtime:10.0
WORKDIR /app
COPY --from=build /app/publish .
EXPOSE 5122
ENTRYPOINT ["dotnet", "BookingService.API.dll"]
```

**Docker Compose for Local Testing:**

```yaml
# docker-compose.yml
version: '3.9'
services:
  api-gateway:
    build: ./ApiGateway
    ports:
      - "5049:5049"
  
  auth-service:
    build: ./AuthService.API
    ports:
      - "5228:5228"
    environment:
      ConnectionStrings__AuthDb: "Server=sql-server;Database=AIRLINE_AUTHENTICATION;..."
  
  flight-service:
    build: ./FlightService.API
    ports:
      - "5090:5090"
  
  booking-service:
    build: ./BookingService.API
    ports:
      - "5122:5122"
  
  payment-service:
    build: ./PaymentService.API
    ports:
      - "5180:5180"
  
  notification-service:
    build: ./NotificationService.API
    ports:
      - "5137:5137"
  
  sql-server:
    image: mcr.microsoft.com/mssql/server:2022-latest
    environment:
      ACCEPT_EULA: Y
      SA_PASSWORD: YourPassword@123
    ports:
      - "1433:1433"
  
  rabbitmq:
    image: rabbitmq:3-management
    ports:
      - "5672:5672"
      - "15672:15672"

  passenger-portal:
    build: ./PassengerPortal
    ports:
      - "4201:80"
  
  admin-portal:
    build: ./AdminPortal
    ports:
      - "4200:80"
```

**Run Everything Locally:**
```bash
docker-compose up
# All services running in isolated containers
# Services communicate via container network
```

**Production Deployment (Kubernetes ready):**

```bash
# Build images
docker build -t airline-booking/auth-service:1.0 ./AuthService.API
docker build -t airline-booking/booking-service:1.0 ./BookingService.API

# Tag and push to registry
docker tag airline-booking/auth-service:1.0 myregistry.azurecr.io/auth-service:1.0
docker push myregistry.azurecr.io/auth-service:1.0

# Deploy on Kubernetes (example)
kubectl apply -f auth-service-deployment.yaml
kubectl apply -f booking-service-deployment.yaml
```

---

## **Q15: How would you approach learning something new quickly?**

### Answer:

Great question! This is exactly how I built this project.

**Example: Learning RabbitMQ for Event-Driven Architecture**

**Phase 1: Understanding the Concept (2-3 hours)**
- Watched YouTube tutorials on RabbitMQ vs other message brokers
- Read official documentation on "Publisher-Subscriber Pattern"
- Understood why: Decouples services, ensures reliability, handles failures

**Phase 2: Hands-On Learning (2-3 hours)**
- Set up RabbitMQ locally using Docker
- Created simple producer → publishes message
- Created simple consumer → consumes message
- Verified messages are persisted (not lost if consumer is down)

**Phase 3: Implementation (4-5 hours)**
- Integrated RabbitMQ into BookingService
- Published "BookingCreated" event when booking is created
- Created event handler in PaymentService to consume "BookingCreated"
- Tested: Create booking → PaymentService processes it

**Phase 4: Error Handling (2-3 hours)**
- What if PaymentService is down?
- Verified message stays in queue
- PaymentService comes back up → automatically processes queued messages
- Tested retry logic for failed handlers

**Phase 5: Production Readiness (2-3 hours)**
- Added dead letter queues for permanently failed messages
- Implemented logging for each event
- Added monitoring/alerting

**Time Investment:** ~15 hours total

**Key Learning Principles I Use:**
1. **Concept First:** Understand "why" before "how"
2. **Small Experiments:** Write throwaway code to test ideas
3. **Documentation:** Read official docs, not just blogs
4. **Testing:** Verify understanding with tests
5. **Integration:** Implement in real project once confident
6. **Iteration:** Improve based on real usage

---

## **Final Tips for Interview Success**

✅ **Be Specific:** Reference actual code/files
✅ **Show Reasoning:** Explain trade-offs, not just decisions
✅ **Admit Challenges:** Show you can overcome obstacles
✅ **Ask Questions:** "How would you approach X?" shows curiosity
✅ **Highlight Learning:** Show growth mindset
✅ **End with Impact:** Explain business value, not just tech

---

## **Questions You Should Ask Back**

1. "What does your BU do, and how does technology support it?"
2. "What are the main technical challenges your team faces?"
3. "How do you approach technical debt and refactoring?"
4. "What's the team size and how do you organize projects?"
5. "What's your deployment process and how often do you release?"
6. "How do you mentor junior developers?"

---

Good luck with your interview! You've built an impressive system entirely solo. Focus on the architecture decisions and why you made them. 💪
