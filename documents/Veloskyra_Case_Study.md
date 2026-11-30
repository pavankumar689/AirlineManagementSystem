# Veloskyra Airlines - Case Study

> A full-stack airline booking and management platform built with microservices, event-driven integration, AI assistance, and separate passenger/admin portals.

---

## 1. Executive Summary

**Veloskyra Airlines Management System** is a production-style airline platform that digitizes the passenger booking lifecycle from flight discovery and user authentication to seat booking, payment processing, reward points, flight alerts, boarding pass emails, and admin operations. The system uses two Angular portals backed by an Ocelot API Gateway, five ASP.NET Core domain microservices, and one Python FastAPI chatbot microservice named **Aria**.

The project demonstrates practical distributed-system design: bounded contexts, service-owned databases, RabbitMQ event flows, payment orchestration with Razorpay, SMTP-based notifications, and AI-powered passenger support that fetches live flight and booking context from backend services.

| Metric | Value |
|--------|-------|
| **Backend Services** | 6 services + 1 API Gateway |
| **Core .NET Services** | Auth, Flight, Booking, Payment, Notification |
| **AI Service** | Aria Chatbot - Python FastAPI |
| **Databases** | 5 SQL Server databases |
| **Frontend Apps** | PassengerPortal + AdminPortal |
| **Frontend Routes** | 20+ Angular routes across both portals |
| **REST Endpoints** | 30+ service endpoints |
| **Integration Events** | 6 RabbitMQ event contracts |
| **User Roles** | Passenger, Admin, SuperAdmin |
| **External Integrations** | Razorpay, Gmail SMTP, Groq AI |

---

## 2. Problem Statement

Airline booking platforms must coordinate several workflows that are difficult to manage in a single tightly coupled application:

1. **Passenger self-service complexity** - Users need search, booking, payment, cancellation, reward points, booking history, flight alerts, baggage guidance, boarding passes, and support in one cohesive journey.

2. **Admin operations isolation** - Administrative users need controlled access to airports, flights, schedules, bookings, and account management without exposing internal features to passengers.

3. **Payment and booking consistency** - A booking can be created before a payment is verified. The system must keep booking status, payment records, seat inventory, rewards, and notifications synchronized.

4. **Distributed notifications** - Booking confirmations, cancellations, boarding passes, and flight status changes must be delivered without blocking the core transaction path.

5. **AI support with secure context** - A chatbot should answer passenger questions using live system data while keeping AI API keys server-side and avoiding direct browser access to sensitive integrations.

6. **Independent service evolution** - Authentication, flight inventory, booking, payments, notifications, and chatbot logic change at different rates and should be deployable independently.

---

## 3. Solution Architecture

### 3.1 High-Level System Architecture

```text
┌──────────────────────────────────────────────────────────────┐
│                    FRONTEND PORTALS                          │
│  PassengerPortal - Angular 21 - Bootstrap - QR Code          │
│  AdminPortal     - Angular 21 - Bootstrap - Admin Console    │
│  Passenger: http://localhost:4201  Admin: http://localhost:4200 │
└──────────────────────────┬───────────────────────────────────┘
                           │ REST / JWT / HttpOnly refresh token
                           ▼
┌──────────────────────────────────────────────────────────────┐
│               API GATEWAY - Ocelot + Polly                   │
│  Route Mapping - JWT Validation - Identity Header Injection  │
│  Gateway Base URL: http://localhost:5049                     │
└───────┬──────────┬──────────┬──────────┬──────────┬─────────┘
        │          │          │          │          │
        ▼          ▼          ▼          ▼          ▼
┌────────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐
│ Auth API   │ │ Flight   │ │ Booking  │ │ Payment  │ │ Notification │
│ .NET 10    │ │ API      │ │ API      │ │ API      │ │ API          │
│ Users      │ │ Airports │ │ PNR      │ │ Razorpay │ │ Email alerts │
│ JWT        │ │ Flights  │ │ Seats    │ │ Verify   │ │ Boarding PDF │
│ Rewards    │ │ Schedule │ │ Cancel   │ │ Events   │ │ Status mail  │
└─────┬──────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘ └──────┬───────┘
      │             │            │            │              │
      ▼             ▼            ▼            ▼              ▼
┌────────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐
│ Auth DB    │ │ Flight DB│ │ Booking  │ │ Payment  │ │ Notification │
│            │ │          │ │ DB       │ │ DB       │ │ DB           │
└────────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────────┘
        ▲          ▲            ▲            ▲              ▲
        └──────────┴────────────┴────┬───────┴──────────────┘
                                      │
                         ┌────────────┴────────────┐
                         │ RabbitMQ Event Broker   │
                         │ booking/payment/status  │
                         └─────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│              ChatbotService.API - Aria                       │
│  Python 3.12 - FastAPI - Groq - httpx - Pydantic             │
│  Fetches live flight and booking context through services     │
└──────────────────────────────────────────────────────────────┘
```

### 3.2 Design Decisions and Rationale

| Decision | Rationale |
|----------|-----------|
| **Microservices architecture** | Separates identity, flight inventory, booking, payments, notifications, and AI support into independently deployable services. |
| **Ocelot API Gateway** | Provides a single backend entry point for both portals and centralizes routing, JWT validation, and identity header forwarding. |
| **Database per service** | Keeps service data ownership clear while allowing each domain schema to evolve independently. |
| **RabbitMQ events** | Decouples booking, payment, notification, and flight-status workflows through durable asynchronous messages. |
| **Booking/payment saga** | Coordinates pending bookings, Razorpay order verification, booking confirmation, rewards, and email notifications. |
| **Python chatbot service** | Uses the Python AI ecosystem for Aria while the transactional services remain in ASP.NET Core. |
| **Separate portals** | Keeps passenger workflows and admin operations distinct, improving security boundaries and UI clarity. |
| **Clean layering** | Each .NET service follows API, Application, Domain, and Infrastructure project separation. |

---

## 4. Technology Stack

### 4.1 Frontend

| Technology | Version | Purpose |
|------------|---------|---------|
| Angular | 21.2.x | Passenger and admin single-page applications |
| TypeScript | 5.9.x | Type-safe frontend development |
| Bootstrap | 5.3.x | Responsive UI layout and styling |
| Bootstrap Icons | 1.13.x | Portal iconography |
| RxJS | 7.8.x | Reactive HTTP and UI state handling |
| qrcode | 1.5.x | Boarding pass QR code generation |
| Angular CLI / Vite build | 21.2.x | Local development and production builds |
| Nginx | Docker image layer | Serves built Angular portals in containers |

### 4.2 Backend

| Technology | Version | Purpose |
|------------|---------|---------|
| .NET | 10.0 target framework | Runtime for core airline microservices |
| ASP.NET Core Web API | 10.x | REST APIs for domain services |
| Entity Framework Core | 10.0.x | SQL Server ORM and data access |
| SQL Server Provider | 10.0.x | EF Core integration with SQL Server |
| Ocelot | 24.1.x | API Gateway routing |
| Polly | 8.6.x | Gateway resiliency policies |
| RabbitMQ.Client | 7.x | Event publishing and consuming |
| BCrypt.Net-Next | 4.1.x | Password hashing |
| NLog | 5.3.x | Structured application logging |
| Swashbuckle / Scalar | 6.9.x / 2.13.x | API documentation |
| QuestPDF | 2024.10.x | Boarding pass PDF generation |

### 4.3 AI and Python Service

| Technology | Version | Purpose |
|------------|---------|---------|
| Python | 3.12 | Runtime for Aria chatbot |
| FastAPI | 0.115.x | Chatbot REST API |
| Uvicorn | 0.32.x | ASGI server |
| httpx | 0.28.x | Async calls to flight, booking, and auth services |
| Pydantic | 2.10.x | Request/response validation |
| Groq SDK | 0.15.x | Server-side LLM integration |

### 4.4 Infrastructure and External Services

| Technology / Service | Purpose |
|----------------------|---------|
| SQL Server 2022 | Service-owned relational databases |
| RabbitMQ 3 Management | Durable event broker and management UI |
| Docker Compose | Local orchestration for infrastructure, services, gateway, chatbot, and portals |
| Razorpay | Payment order creation and signature verification |
| Gmail SMTP / MailKit | Password reset, booking, boarding pass, and alert emails |

---

## 5. Microservice Breakdown

### 5.1 Auth Service

**Responsibility:** Identity, role management, sessions, password reset, and reward points.

| Feature | Implementation Detail |
|---------|----------------------|
| Registration | Creates passenger accounts while preventing public creation of Admin/SuperAdmin roles |
| Login | Verifies BCrypt password hash and returns JWT access token |
| Refresh Tokens | Stores refresh tokens and rotates them through HttpOnly cookies |
| Logout | Revokes stored refresh tokens |
| Admin Creation | SuperAdmin/Admin flow for creating admin accounts |
| User Management | Lists users and prevents deletion of the seeded SuperAdmin |
| Profile | Gets and updates authenticated user profile details |
| Password Reset | Sends reset email through MailKit/Gmail SMTP |
| Reward Points | Earn, redeem, refund, and view reward point history |

**Database:** `AIRLINE_AUTHENTICATION`  
**Core entities:** `Users`, `RefreshTokens`, `PasswordResetTokens`, `RewardPointsLogs`

---

### 5.2 Flight Service

**Responsibility:** Airports, flights, schedules, seat availability, and flight status.

| Feature | Implementation Detail |
|---------|----------------------|
| Airport Management | Admin CRUD for airport records |
| Flight Management | Admin CRUD for airline flight definitions |
| Schedule Search | Passenger-facing search by source, destination, and date |
| Schedule Management | Admin creates and updates scheduled flights |
| Seat Inventory | Deducts and releases class-level seat availability during booking lifecycle |
| Flight Status Updates | Publishes `flight-status-changed` events for subscribed passengers |
| RabbitMQ Publishing | Emits durable status-change messages without failing the core update when messaging is unavailable |

**Database:** `AIRLINE_FLIGHT`  
**Core entities:** `Airports`, `Flights`, `Schedules`

---

### 5.3 Booking Service

**Responsibility:** Booking creation, PNR lifecycle, passenger records, cancellations, and booking status synchronization.

| Feature | Implementation Detail |
|---------|----------------------|
| Booking Creation | Creates pending bookings with passenger details and schedule metadata |
| PNR Generation | Groups passenger booking data under a passenger-facing reference |
| Occupied Seats | Exposes occupied seats for a schedule to avoid duplicate seat selection in the UI |
| My Bookings | Returns bookings scoped to the authenticated passenger |
| Admin Booking View | Provides all booking records for admin operations |
| Cancellation | Cancels bookings, releases seats, and publishes cancellation events |
| Confirmation | Updates booking status after successful payment verification |
| Saga Participation | Publishes `booking-created` and consumes payment success/failure events |

**Database:** `AIRLINE_BOOKING`  
**Core entities:** `Bookings`, `Payments` reference model

---

### 5.4 Payment Service

**Responsibility:** Razorpay order creation, payment verification, payment persistence, and payment event publishing.

| Feature | Implementation Detail |
|---------|----------------------|
| Payment Listing | Admin can view all payment records |
| Passenger Payments | Passenger can view only their payment history |
| Razorpay Order | Creates Razorpay checkout orders with amount and booking context |
| Signature Verification | Validates Razorpay HMAC signature before marking payment successful |
| Booking Confirmation | Calls Booking Service to confirm booking after verified payment |
| Reward Integration | Calls Auth Service to award reward points on successful payments |
| Event Publishing | Emits `payment-completed` or `payment-failed` events through RabbitMQ |

**Database:** `AIRLINE_PAYMENT`  
**Core entities:** `Payments`

---

### 5.5 Notification Service

**Responsibility:** Passenger alerts, transactional email delivery, and boarding pass generation.

| Feature | Implementation Detail |
|---------|----------------------|
| Alert Subscription | Passengers subscribe to schedule-specific flight alerts |
| My Alerts | Passengers view active alert subscriptions |
| Alert Removal | Passengers delete alert subscriptions |
| Booking Emails | Consumes booking confirmation and cancellation events |
| Flight Status Emails | Consumes flight status change events and notifies subscribed passengers |
| Boarding Pass PDF | Generates PDF boarding passes using QuestPDF |
| SMTP Delivery | Sends HTML emails through MailKit and Gmail SMTP |

**Database:** `AIRLINE_NOTIFICATION`  
**Core entities:** `FlightAlerts`, `NotificationLogs`

---

### 5.6 Chatbot Service - Aria

**Responsibility:** AI-powered passenger assistance using live airline context.

| Feature | Implementation Detail |
|---------|----------------------|
| Health Endpoint | `/health` supports Docker and gateway checks |
| Suggested Questions | Provides starter prompts for common passenger queries |
| Chat Message API | Accepts passenger message, optional session ID, page context, and identity headers |
| Session Memory | Keeps recent conversation turns in an in-memory session store |
| Live Context Fetching | Uses `httpx` to call Flight, Booking, and Auth services |
| Route Intent Detection | Extracts routes such as "Delhi to Dubai" and maps cities to IATA codes |
| Secure AI Integration | Keeps the Groq API key in server-side environment variables |
| Fault Isolation | Chat failures do not affect booking, payment, or admin operations |

**Runtime:** Python 3.12 + FastAPI  
**Host Port:** `8100` through Docker Compose  
**Gateway Path:** `/chatbot/*`

---

## 6. Key Technical Implementations

### 6.1 Event-Driven Architecture with RabbitMQ

The system uses RabbitMQ durable queues to synchronize workflows that span services. Event messages are used for booking, payment, cancellation, and flight-status notifications.

```text
BOOKING SERVICE
  ├── booking-created ───────────────► Payment Service
  └── booking-cancelled ─────────────► Notification Service

PAYMENT SERVICE
  ├── payment-completed ─────────────► Booking Service
  └── payment-failed ────────────────► Booking Service

BOOKING SERVICE
  └── booking-confirmed ─────────────► Notification Service

FLIGHT SERVICE
  └── flight-status-changed ─────────► Notification Service
```

| Event | Publisher | Consumer | Purpose |
|-------|-----------|----------|---------|
| `booking-created` | Booking Service | Payment Service | Creates payment tracking record after pending booking |
| `payment-completed` | Payment Service | Booking Service | Confirms booking and triggers downstream confirmation flow |
| `payment-failed` | Payment Service | Booking Service | Cancels or compensates failed payment bookings |
| `booking-confirmed` | Booking Service | Notification Service | Sends confirmation and boarding-pass email |
| `booking-cancelled` | Booking Service | Notification Service | Sends cancellation notification |
| `flight-status-changed` | Flight Service | Notification Service | Emails passengers subscribed to alerts |

---

### 6.2 Booking and Payment Saga

The booking flow is a practical saga that combines synchronous calls for immediate consistency with asynchronous events for downstream workflows.

```text
Step 1: Passenger searches schedules
        -> Flight Service returns matching schedules and available seats

Step 2: Passenger submits booking
        -> Booking Service validates schedule and passenger details
        -> Booking is persisted as Pending
        -> Booking Service publishes booking-created

Step 3: Passenger pays through Razorpay
        -> Payment Service creates Razorpay order
        -> Frontend opens Razorpay checkout
        -> Razorpay returns payment ID and signature

Step 4: Payment verification
        -> Payment Service verifies signature
        -> Payment status becomes Success
        -> Payment Service calls Booking Service to confirm booking
        -> Payment Service calls Auth Service to award reward points
        -> Payment Service publishes payment-completed

Step 5: Notification
        -> Booking Service publishes booking-confirmed
        -> Notification Service sends email and boarding pass PDF

Compensation:
        -> Failed payment publishes payment-failed
        -> Booking Service cancels pending booking and releases seat inventory
        -> Notification Service can notify the passenger when cancellation occurs
```

---

### 6.3 Seat Inventory Protection

Veloskyra avoids inconsistent seat counts by centralizing schedule inventory in the Flight Service and letting the Booking Service coordinate inventory changes through service calls.

| Protection Layer | Mechanism | Result |
|------------------|-----------|--------|
| Schedule lookup | Booking validates schedule details before creating a booking | Prevents booking against invalid schedules |
| Occupied seat API | Frontend checks occupied seats by schedule | Reduces duplicate seat selection at UI level |
| Deduct seat operation | Booking confirmation calls Flight Service `deduct-seat` | Inventory decreases only when booking is confirmed |
| Release seat operation | Cancellation calls Flight Service `release-seat` | Seats return to inventory when booking is cancelled |
| Rollback path | Booking Service releases already deducted seats if confirmation fails mid-flow | Prevents partial confirmation inconsistencies |

---

### 6.4 Gateway Security and Identity Propagation

All portal traffic flows through Ocelot. The gateway validates protected routes and forwards identity details to downstream services through headers.

```text
Angular Portal
   -> Authorization: Bearer <JWT>
   -> Ocelot Gateway
      -> validates JWT
      -> forwards request
      -> adds X-User-Id, X-User-Name, X-User-Email, X-User-Role
   -> Domain Service
      -> uses headers for passenger/admin scoping
```

| Layer | Responsibility |
|-------|----------------|
| Frontend guards | Prevent unauthenticated access to protected Angular routes |
| HTTP interceptors | Attach JWT access token to API calls |
| Gateway | Validates JWT and maps upstream paths to service endpoints |
| Auth Service | Issues JWT, rotates refresh tokens, manages user roles |
| Domain APIs | Scope passenger data using identity headers |

---

### 6.5 Aria Chatbot Context Pipeline

Aria is implemented as a separate FastAPI service so AI logic can evolve independently from the transactional backend.

```text
Passenger Portal Chat Widget
   -> POST /chatbot/api/chatbot/message
   -> API Gateway
   -> ChatbotService.API
      -> parse passenger intent
      -> fetch live schedules/bookings when needed
      -> build prompt with airline policies and context
      -> call Groq API
      -> return answer with session ID
```

| Capability | Implementation Detail |
|------------|----------------------|
| Context-aware answers | Calls Flight and Booking services using service URLs from environment variables |
| Route understanding | Maps city names and airport aliases to IATA codes |
| Session continuity | Maintains recent chat history per session |
| API key security | `GROQ_API_KEY` stays in the backend container |
| Graceful degradation | If no key is configured, the service logs a warning instead of exposing secrets |

---

## 7. User Role Workflows

### 7.1 Passenger Journey

```text
Landing Page
  -> Register / Login
  -> Search Flights
  -> Select Schedule and Class
  -> Enter Passenger Details
  -> Create Pending Booking
  -> Pay via Razorpay
  -> Booking Confirmed
  -> Email + Boarding Pass
  -> Manage Bookings / Alerts / Rewards
  -> Ask Aria for assistance
```

**Passenger features:**

- Search available schedules by route and travel date.
- Register, login, refresh sessions, reset passwords, and update profile.
- Create bookings for one or more passengers.
- Pay through Razorpay checkout.
- View booking details, payment history, and reward points.
- Cancel bookings and release inventory.
- Subscribe to flight status alerts.
- Generate or view boarding pass information.
- Use Aria for booking, PNR, flight, baggage, cancellation, and refund questions.

---

### 7.2 Admin and SuperAdmin Workflow

```text
Admin Portal Login
  -> Dashboard
  -> Manage Flights
  -> Manage Schedules
  -> Manage Airports
  -> View Bookings
  -> Manage Admin Accounts
```

| Area | Features |
|------|----------|
| **Dashboard** | Operational overview for the admin portal |
| **Flights** | Create, update, delete, and view airline flight definitions |
| **Schedules** | Manage dated flight schedules, capacity, pricing, and status |
| **Airports** | Maintain airport records for route search and scheduling |
| **Bookings** | View system-wide booking records |
| **Admins** | Create and manage admin accounts, with SuperAdmin restrictions |

**Role model:**

| Role | Permissions |
|------|-------------|
| **Passenger** | Uses passenger portal workflows: search, book, pay, cancel, profile, rewards, alerts, chatbot |
| **Admin** | Uses admin portal to manage airline operational data |
| **SuperAdmin** | Seeded privileged user with admin-management protection |

---

## 8. Database Architecture

### 8.1 Database-per-Service Pattern

Each core .NET service owns a logical SQL Server database. Docker Compose runs one SQL Server 2022 container, while each service connects to its own database.

```text
SQL Server 2022
├── AIRLINE_AUTHENTICATION  -> Auth Service
├── AIRLINE_FLIGHT          -> Flight Service
├── AIRLINE_BOOKING         -> Booking Service
├── AIRLINE_PAYMENT         -> Payment Service
└── AIRLINE_NOTIFICATION    -> Notification Service
```

### 8.2 Cross-Service References

Cross-service references are logical identifiers, not shared database foreign keys.

| Reference | From Service | To Service | Purpose |
|-----------|--------------|------------|---------|
| `UserId` | Booking / Payment / Notification | Auth | Passenger ownership and reward points |
| `ScheduleId` | Booking / Notification | Flight | Flight schedule tied to a booking or alert |
| `BookingId` | Payment | Booking | Payment verification and booking confirmation |
| `PNR` | Booking / Notification | Booking | Passenger-facing booking reference |
| `FlightNumber` | Booking / Notification | Flight | Email and boarding pass context |

Data consistency is maintained through events and service APIs rather than direct database joins.

---

## 9. API Gateway Route Architecture

All frontend calls use the gateway at `http://localhost:5049`.

| Upstream Pattern | Downstream Service | Purpose |
|------------------|-------------------|---------|
| `/auth/*` | Auth Service | Login, registration, refresh, profile, rewards, admin management |
| `/flights/*` | Flight Service | Airports, flights, schedules, seat inventory, status updates |
| `/bookings/*` | Booking Service | Booking creation, occupied seats, my bookings, cancellations, confirmations |
| `/payments/*` | Payment Service | Razorpay orders, payment verification, payment history |
| `/notifications/*` | Notification Service | Flight alerts and notification workflows |
| `/chatbot/*` | Chatbot Service | Aria chat messages, suggested questions, sessions, health |

The gateway also forwards authenticated user details using `X-User-*` headers so downstream services can scope data without duplicating JWT parsing in every controller.

---

## 10. DevOps and Deployment

### 10.1 Docker Compose Orchestration

The system is containerized for local development and integration testing.

| Container | Port Mapping | Responsibility |
|-----------|--------------|----------------|
| `veloskyra-sqlserver` | `1433:1433` | SQL Server 2022 database host |
| `veloskyra-rabbitmq` | `5672:5672`, `15672:15672` | RabbitMQ broker and management UI |
| `veloskyra-auth` | `5228:8080` | Auth Service |
| `veloskyra-flight` | `5090:8080` | Flight Service |
| `veloskyra-booking` | `5122:8080` | Booking Service |
| `veloskyra-payment` | `5180:8080` | Payment Service |
| `veloskyra-notification` | `5137:8080` | Notification Service |
| `veloskyra-chatbot` | `8100:8000` | Aria FastAPI service |
| `veloskyra-gateway` | `5049:8080` | Ocelot API Gateway |
| `veloskyra-passenger-portal` | `4201:80` | Passenger Angular app through nginx |
| `veloskyra-admin-portal` | `4200:80` | Admin Angular app through nginx |

**Startup order:** SQL Server and RabbitMQ start first, followed by microservices, chatbot, gateway, and frontend portals.

### 10.2 Configuration and Secrets

| Configuration | Source |
|---------------|--------|
| SQL Server connection strings | Docker Compose environment variables |
| JWT issuer, audience, and key | Gateway and Auth Service environment variables |
| RabbitMQ host | Service environment variables |
| Razorpay keys | Payment Service environment variables |
| SMTP credentials | Auth and Notification Service environment variables |
| Groq API key | Chatbot Service environment variable |

### 10.3 Health and Operations

- SQL Server has a container health check using `sqlcmd`.
- RabbitMQ has a container health check using `rabbitmq-diagnostics ping`.
- Chatbot Service exposes `/health` for container and gateway checks.
- Services log through NLog or Python logging.
- RabbitMQ consumers retry broker connections with delay during startup.

---

## 11. Design Patterns Applied

| Pattern | Where Applied | Benefit |
|---------|---------------|---------|
| **Microservices** | Backend service boundaries | Independent development, deployment, and scaling |
| **API Gateway** | Ocelot gateway | Single frontend entry point and centralized routing/security |
| **Database per Service** | Auth, Flight, Booking, Payment, Notification | Data ownership and schema independence |
| **Event-Driven Architecture** | RabbitMQ booking/payment/notification events | Loose coupling and asynchronous workflows |
| **Saga Pattern** | Booking and payment lifecycle | Coordinates distributed state changes with compensation |
| **Repository/Service Layer** | Application and Infrastructure projects | Separates business use cases from persistence details |
| **Clean Architecture** | API/Application/Domain/Infrastructure projects | Keeps domain logic isolated from delivery and infrastructure |
| **JWT Authentication** | Auth Service and Gateway | Stateless access control for portals and APIs |
| **Refresh Token Rotation** | Auth Service | Safer long-lived sessions with revocation support |
| **Background Consumers** | Booking, Payment, Notification services | Processes RabbitMQ events outside request/response paths |
| **Polyglot Service** | Python Aria chatbot | Uses best-fit runtime for AI while preserving backend service boundaries |

---

## 12. Challenges and Solutions

### Challenge 1: Booking and Payment State Consistency

**Problem:** A booking can be created before Razorpay payment succeeds. If payment fails, the booking and inventory should not remain confirmed.

**Solution:** Booking starts as Pending. Payment verification confirms the booking only after Razorpay signature validation. Failure events trigger cancellation and inventory release paths.

---

### Challenge 2: Preventing Seat Inventory Drift

**Problem:** Flight inventory is owned by the Flight Service, but booking operations happen in the Booking Service.

**Solution:** Booking Service uses Flight Service APIs to deduct seats on confirmation and release seats on cancellation. Rollback logic releases seats if confirmation fails after a partial update.

---

### Challenge 3: Email Delivery Without Blocking Core Transactions

**Problem:** SMTP delivery and PDF generation can be slower and less reliable than the booking transaction.

**Solution:** Notification workflows are triggered through RabbitMQ events. The booking/payment flow can complete while Notification Service handles email and boarding pass generation separately.

---

### Challenge 4: Secure AI Chatbot Integration

**Problem:** Passenger support should use AI but should not expose the AI provider key or raw service credentials to the browser.

**Solution:** Aria runs as a backend FastAPI microservice. The frontend calls it through the gateway, and the Groq API key is injected into the container as an environment variable.

---

### Challenge 5: Keeping Passenger and Admin Experiences Separate

**Problem:** Passenger journeys and admin operations have different navigation, access controls, and risk profiles.

**Solution:** The system uses two Angular applications: PassengerPortal for public and passenger workflows, and AdminPortal for operational management. Admin routes are protected and role-aware.

---

## 13. Testing Strategy

| Test Type | Coverage | Framework / Tooling |
|-----------|----------|---------------------|
| Unit Tests | Auth, Flight, Booking, Payment, Notification projects | NUnit |
| Frontend Tests | Angular project test command | Angular test runner |
| API Verification | Swagger/Scalar per service | Service-level API docs |
| Integration Testing | Full system with Docker Compose | SQL Server, RabbitMQ, gateway, APIs, portals |
| Manual End-to-End | Search, booking, payment, cancellation, alerts, chatbot | Browser + Razorpay test mode |

---

## 14. Performance and Scalability

### 14.1 Performance Characteristics

- Services use async/await for non-blocking database, HTTP, RabbitMQ, and email workflows.
- Flight search uses server-side filtering through Flight Service APIs.
- RabbitMQ moves notification and event-driven work out of the synchronous request path.
- Gateway routing centralizes public access and reduces duplicated edge logic.
- Aria fetches live context asynchronously using `httpx`.

### 14.2 Scalability Path

```text
Current Development Topology
  1 container per service
  1 SQL Server container
  1 RabbitMQ container
  2 Angular portal containers

Production Evolution
  ├── Multiple replicas per stateless service
  ├── Gateway behind a load balancer or ingress
  ├── Managed SQL Server or database HA
  ├── RabbitMQ cluster or managed broker
  ├── Redis-backed chatbot sessions
  ├── Centralized logging and distributed tracing
  └── Separate scaling policy for Aria chatbot traffic
```

---

## 15. Lessons Learned

1. **Separate portals simplify ownership.** Passenger and admin workflows are easier to secure and evolve when they are independent Angular applications.

2. **Events keep side effects manageable.** Booking, payment, and notification workflows remain understandable because each service reacts to clear event contracts.

3. **Service-owned databases prevent hidden coupling.** Logical cross-service references keep the domain boundaries visible.

4. **Synchronous calls still have a place.** Payment confirmation uses direct Booking/Auth calls where immediate consistency matters, while events handle downstream work.

5. **AI belongs behind the backend boundary.** A dedicated chatbot service protects API keys, controls context, and isolates failures from core booking flows.

6. **Gateway identity headers reduce duplication.** Downstream services can apply passenger/admin scoping without repeating JWT parsing everywhere.

---

## 16. Future Roadmap

| Enhancement | Description |
|-------------|-------------|
| **Redis Chat Sessions** | Move Aria conversation memory from in-memory storage to Redis for multi-replica deployments |
| **OpenTelemetry** | Add distributed tracing across gateway, services, RabbitMQ consumers, and chatbot calls |
| **Real-Time Flight Updates** | Use SignalR or WebSockets for live status updates in portals |
| **Advanced Seat Locking** | Add time-bound seat holds to reduce payment-time conflicts |
| **Refund Automation** | Extend payment workflows with Razorpay refund initiation and refund-status tracking |
| **Admin Analytics** | Add revenue, route demand, cancellation, and occupancy dashboards |
| **Centralized Secrets** | Move sensitive configuration to a vault or cloud secret manager |
| **Kubernetes Deployment** | Convert Docker Compose topology into production-grade manifests or Helm charts |
| **CI/CD Hardening** | Expand GitHub Actions with test, lint, Docker publish, and deployment stages |

---

## 17. Conclusion

Veloskyra Airlines Management System demonstrates a complete airline booking platform implemented with modern full-stack and distributed-system practices. The system combines Angular portals, ASP.NET Core microservices, SQL Server persistence, RabbitMQ events, Razorpay payments, SMTP notifications, and a Python AI assistant into a cohesive architecture.

The project achieves:

- **Clear domain ownership** through Auth, Flight, Booking, Payment, Notification, and Chatbot services.
- **Operational separation** through dedicated PassengerPortal and AdminPortal applications.
- **Reliable workflow coordination** through booking/payment saga events and direct confirmation calls.
- **Secure authentication** through JWT access tokens, refresh token rotation, roles, and gateway enforcement.
- **Passenger experience depth** through bookings, payments, rewards, alerts, boarding passes, and Aria support.
- **Deployment repeatability** through Docker Compose and containerized services.

Veloskyra is a strong reference implementation for building an airline platform with microservices, event-driven integration, AI assistance, and practical full-stack delivery.

---

**Project Name:** Veloskyra Airlines Management System  
**Architecture:** Microservices with API Gateway and Event-Driven Integration  
**Tech Stack:** Angular 21, .NET 10, SQL Server 2022, RabbitMQ, FastAPI, Groq, Razorpay, Docker  
**Status:** Functional development environment

