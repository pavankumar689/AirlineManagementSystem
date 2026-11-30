# Veloskyra Airlines - ER Diagrams

> Entity relationship documentation for the service-owned databases used by the Veloskyra Airlines Management System.

---

## 1. Overview

Veloskyra follows a **database-per-service** design. Each core .NET microservice owns its own SQL Server database and exposes data through APIs or RabbitMQ events. Cross-service references such as `PassengerId`, `ScheduleId`, `BookingId`, and `PNR` are logical references, not physical foreign keys across databases.

| Service | Database | Main Tables |
|---------|----------|-------------|
| Auth Service | `AIRLINE_AUTHENTICATION` | `Users`, `RefreshTokens`, `PasswordResetTokens`, `RewardPointsLogs` |
| Flight Service | `AIRLINE_FLIGHT` | `Airports`, `Flights`, `Schedules` |
| Booking Service | `AIRLINE_BOOKING` | `Bookings` |
| Payment Service | `AIRLINE_PAYMENT` | `Payments` |
| Notification Service | `AIRLINE_NOTIFICATION` | `FlightAlerts`, `NotificationLogs` |

---

## 2. Platform-Level Logical ER Diagram

This diagram shows the logical references between service databases. Only relationships inside the same database are enforced with EF Core foreign keys. Dashed cross-service concepts are represented here as normal Mermaid links for readability.

```mermaid
erDiagram
    USERS {
        int Id PK
        string FullName
        string Email
        string PasswordHash
        string Role
        int RewardPoints
        datetime CreatedAt
    }

    REFRESH_TOKENS {
        int Id PK
        string Token UK
        int UserId FK
        datetime ExpiryDate
        bool IsRevoked
        datetime CreatedAt
    }

    PASSWORD_RESET_TOKENS {
        int Id PK
        int UserId FK
        string Token UK
        datetime ExpiryDate
        bool IsUsed
        datetime CreatedAt
    }

    REWARD_POINTS_LOGS {
        int Id PK
        int UserId FK
        int Points
        string Type
        string Description
        string ReferenceId
        datetime CreatedAt
    }

    AIRPORTS {
        int Id PK
        string Name
        string Code
        string City
        string Country
    }

    FLIGHTS {
        int Id PK
        string FlightNumber
        string Airline
        int OriginAirportId FK
        int DestinationAirportId FK
        int TotalEconomySeats
        int TotalBusinessSeats
        bool IsActive
    }

    SCHEDULES {
        int Id PK
        int FlightId FK
        datetime DepartureTime
        datetime ArrivalTime
        decimal EconomyPrice
        decimal BusinessPrice
        int AvailableEconomySeats
        int AvailableBusinessSeats
        string Status
    }

    BOOKINGS {
        int Id PK
        int PassengerId
        string PassengerName
        string PassengerEmail
        int ScheduleId
        string FlightNumber
        string Origin
        string Destination
        datetime DepartureTime
        string Class
        string SeatNumber
        decimal TotalAmount
        string Status
        string PNR
        datetime CreatedAt
    }

    PAYMENTS {
        int Id PK
        int BookingId
        int PassengerId
        string PassengerEmail
        string PassengerName
        decimal Amount
        string Method
        string Status
        string FlightNumber
        string Origin
        string Destination
        string SeatNumber
        string Class
        int ScheduleId
        datetime CreatedAt
        datetime PaidAt
        string FailureReason
    }

    FLIGHT_ALERTS {
        int Id PK
        int PassengerId
        string PassengerEmail
        string PassengerName
        int ScheduleId
        string FlightNumber
        string Origin
        string Destination
        datetime DepartureTime
        bool IsActive
        datetime CreatedAt
    }

    NOTIFICATION_LOGS {
        int Id PK
        string ToEmail
        string Subject
        string Type
        bool IsSuccess
        string ErrorMessage
        datetime SentAt
    }

    USERS ||--o{ REFRESH_TOKENS : owns
    USERS ||--o{ PASSWORD_RESET_TOKENS : owns
    USERS ||--o{ REWARD_POINTS_LOGS : earns_redeems

    AIRPORTS ||--o{ FLIGHTS : origin_for
    AIRPORTS ||--o{ FLIGHTS : destination_for
    FLIGHTS ||--o{ SCHEDULES : scheduled_as

    USERS ||--o{ BOOKINGS : logical_passenger
    SCHEDULES ||--o{ BOOKINGS : logical_schedule
    BOOKINGS ||--o{ PAYMENTS : logical_payment
    USERS ||--o{ PAYMENTS : logical_passenger
    SCHEDULES ||--o{ PAYMENTS : logical_schedule
    USERS ||--o{ FLIGHT_ALERTS : logical_subscriber
    SCHEDULES ||--o{ FLIGHT_ALERTS : logical_alert_target
```

---

## 3. Auth Service ER Diagram

**Database:** `AIRLINE_AUTHENTICATION`  
**DbContext:** `AuthDbContext`

The Auth database stores user identity, refresh sessions, password reset tokens, and reward point ledger entries. `RefreshTokens.Token` and `PasswordResetTokens.Token` are unique indexes. Deleting a user cascades to refresh tokens, password reset tokens, and reward point logs.

```mermaid
erDiagram
    USERS {
        int Id PK
        string FullName
        string Email
        string PasswordHash
        string Role
        int RewardPoints
        datetime CreatedAt
    }

    REFRESH_TOKENS {
        int Id PK
        string Token UK
        int UserId FK
        datetime ExpiryDate
        bool IsRevoked
        datetime CreatedAt
    }

    PASSWORD_RESET_TOKENS {
        int Id PK
        int UserId FK
        string Token UK
        datetime ExpiryDate
        bool IsUsed
        datetime CreatedAt
    }

    REWARD_POINTS_LOGS {
        int Id PK
        int UserId FK
        int Points
        string Type
        string Description
        string ReferenceId
        datetime CreatedAt
    }

    USERS ||--o{ REFRESH_TOKENS : has
    USERS ||--o{ PASSWORD_RESET_TOKENS : has
    USERS ||--o{ REWARD_POINTS_LOGS : has
```

### Auth Service Table Details

| Table | Primary Key | Important Fields | Relationships |
|-------|-------------|------------------|---------------|
| `Users` | `Id` | `FullName`, `Email`, `PasswordHash`, `Role`, `RewardPoints`, `CreatedAt` | Parent table for tokens and reward logs |
| `RefreshTokens` | `Id` | `Token`, `UserId`, `ExpiryDate`, `IsRevoked`, `CreatedAt` | Many-to-one with `Users`; cascade delete |
| `PasswordResetTokens` | `Id` | `UserId`, `Token`, `ExpiryDate`, `IsUsed`, `CreatedAt` | Many-to-one with `Users`; cascade delete |
| `RewardPointsLogs` | `Id` | `UserId`, `Points`, `Type`, `Description`, `ReferenceId`, `CreatedAt` | Many-to-one with `Users`; cascade delete |

---

## 4. Flight Service ER Diagram

**Database:** `AIRLINE_FLIGHT`  
**DbContext:** `FlightDbContext`

The Flight database owns airports, flight definitions, and dated schedules. Each `Flight` has two airport references: origin and destination. Both airport relationships use `DeleteBehavior.NoAction` to avoid multiple cascade paths in SQL Server.

```mermaid
erDiagram
    AIRPORTS {
        int Id PK
        string Name
        string Code
        string City
        string Country
    }

    FLIGHTS {
        int Id PK
        string FlightNumber
        string Airline
        int OriginAirportId FK
        int DestinationAirportId FK
        int TotalEconomySeats
        int TotalBusinessSeats
        bool IsActive
    }

    SCHEDULES {
        int Id PK
        int FlightId FK
        datetime DepartureTime
        datetime ArrivalTime
        decimal EconomyPrice
        decimal BusinessPrice
        int AvailableEconomySeats
        int AvailableBusinessSeats
        string Status
    }

    AIRPORTS ||--o{ FLIGHTS : origin_airport
    AIRPORTS ||--o{ FLIGHTS : destination_airport
    FLIGHTS ||--o{ SCHEDULES : has
```

### Flight Service Table Details

| Table | Primary Key | Important Fields | Relationships |
|-------|-------------|------------------|---------------|
| `Airports` | `Id` | `Name`, `Code`, `City`, `Country` | Referenced by `Flights.OriginAirportId` and `Flights.DestinationAirportId` |
| `Flights` | `Id` | `FlightNumber`, `Airline`, `OriginAirportId`, `DestinationAirportId`, `TotalEconomySeats`, `TotalBusinessSeats`, `IsActive` | Many-to-one with origin airport; many-to-one with destination airport |
| `Schedules` | `Id` | `FlightId`, `DepartureTime`, `ArrivalTime`, `EconomyPrice`, `BusinessPrice`, `AvailableEconomySeats`, `AvailableBusinessSeats`, `Status` | Many-to-one with `Flights` |

### Seeded Airports

| Id | Code | City | Airport |
|----|------|------|---------|
| 1 | `DEL` | Delhi | Indira Gandhi International Airport |
| 2 | `BOM` | Mumbai | Chhatrapati Shivaji Maharaj International Airport |
| 3 | `BLR` | Bangalore | Kempegowda International Airport |
| 4 | `MAA` | Chennai | Chennai International Airport |

---

## 5. Booking Service ER Diagram

**Database:** `AIRLINE_BOOKING`  
**DbContext:** `BookingDbContext`

The Booking database stores passenger booking records and denormalized flight details needed for passenger history and admin views. The `Booking.Payment` navigation property is explicitly ignored in EF Core because Payment data is owned by the Payment Service.

```mermaid
erDiagram
    BOOKINGS {
        int Id PK
        int PassengerId
        string PassengerName
        string PassengerEmail
        int ScheduleId
        string FlightNumber
        string Origin
        string Destination
        datetime DepartureTime
        string Class
        string SeatNumber
        decimal TotalAmount
        string Status
        string PNR
        datetime CreatedAt
    }
```

### Booking Service Table Details

| Table | Primary Key | Important Fields | Logical References |
|-------|-------------|------------------|--------------------|
| `Bookings` | `Id` | `PassengerId`, `PassengerName`, `PassengerEmail`, `ScheduleId`, `FlightNumber`, `Origin`, `Destination`, `DepartureTime`, `Class`, `SeatNumber`, `TotalAmount`, `Status`, `PNR`, `CreatedAt` | `PassengerId` logically references Auth `Users.Id`; `ScheduleId` logically references Flight `Schedules.Id` |

### Booking Status Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Confirmed: Razorpay payment verified
    Pending --> Cancelled: payment failed or user cancelled
    Confirmed --> Cancelled: passenger/admin cancellation
```

---

## 6. Payment Service ER Diagram

**Database:** `AIRLINE_PAYMENT`  
**DbContext:** `PaymentDbContext`

The Payment database owns Razorpay payment records. `BookingId`, `PassengerId`, and `ScheduleId` are logical references to other services, not EF Core foreign keys.

```mermaid
erDiagram
    PAYMENTS {
        int Id PK
        int BookingId
        int PassengerId
        string PassengerEmail
        string PassengerName
        decimal Amount
        string Method
        string Status
        string FlightNumber
        string Origin
        string Destination
        string SeatNumber
        string Class
        int ScheduleId
        datetime CreatedAt
        datetime PaidAt
        string FailureReason
    }
```

### Payment Service Table Details

| Table | Primary Key | Important Fields | Logical References |
|-------|-------------|------------------|--------------------|
| `Payments` | `Id` | `BookingId`, `PassengerId`, `PassengerEmail`, `PassengerName`, `Amount`, `Method`, `Status`, `FlightNumber`, `Origin`, `Destination`, `SeatNumber`, `Class`, `ScheduleId`, `CreatedAt`, `PaidAt`, `FailureReason` | `BookingId` logically references Booking `Bookings.Id`; `PassengerId` logically references Auth `Users.Id`; `ScheduleId` logically references Flight `Schedules.Id` |

### Payment Status Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Success: Razorpay signature verified
    Pending --> Failed: verification failed or checkout failed
```

---

## 7. Notification Service ER Diagram

**Database:** `AIRLINE_NOTIFICATION`  
**DbContext:** `NotificationDbContext`

The Notification database stores passenger alert subscriptions and delivery logs. Alert rows duplicate passenger and flight details so notification delivery does not require cross-database joins.

```mermaid
erDiagram
    FLIGHT_ALERTS {
        int Id PK
        int PassengerId
        string PassengerEmail
        string PassengerName
        int ScheduleId
        string FlightNumber
        string Origin
        string Destination
        datetime DepartureTime
        bool IsActive
        datetime CreatedAt
    }

    NOTIFICATION_LOGS {
        int Id PK
        string ToEmail
        string Subject
        string Type
        bool IsSuccess
        string ErrorMessage
        datetime SentAt
    }
```

### Notification Service Table Details

| Table | Primary Key | Important Fields | Logical References |
|-------|-------------|------------------|--------------------|
| `FlightAlerts` | `Id` | `PassengerId`, `PassengerEmail`, `PassengerName`, `ScheduleId`, `FlightNumber`, `Origin`, `Destination`, `DepartureTime`, `IsActive`, `CreatedAt` | `PassengerId` logically references Auth `Users.Id`; `ScheduleId` logically references Flight `Schedules.Id` |
| `NotificationLogs` | `Id` | `ToEmail`, `Subject`, `Type`, `IsSuccess`, `ErrorMessage`, `SentAt` | Standalone audit table for email delivery attempts |

---

## 8. Cross-Service Reference Matrix

| Field | Stored In | References | Enforcement |
|-------|-----------|------------|-------------|
| `Bookings.PassengerId` | Booking DB | `Users.Id` in Auth DB | Logical only |
| `Bookings.ScheduleId` | Booking DB | `Schedules.Id` in Flight DB | Logical only |
| `Payments.BookingId` | Payment DB | `Bookings.Id` in Booking DB | Logical only |
| `Payments.PassengerId` | Payment DB | `Users.Id` in Auth DB | Logical only |
| `Payments.ScheduleId` | Payment DB | `Schedules.Id` in Flight DB | Logical only |
| `FlightAlerts.PassengerId` | Notification DB | `Users.Id` in Auth DB | Logical only |
| `FlightAlerts.ScheduleId` | Notification DB | `Schedules.Id` in Flight DB | Logical only |
| `RewardPointsLogs.ReferenceId` | Auth DB | Booking ID or PNR | Logical only |

---

## 9. Data Ownership Notes

- **Auth Service owns identity and rewards.** Other services store `PassengerId`, name, and email snapshots for operational history.
- **Flight Service owns inventory.** Booking and notification records store schedule and route snapshots but do not own schedule definitions.
- **Booking Service owns booking state.** Payment Service references bookings by `BookingId` and publishes payment events back to Booking Service.
- **Payment Service owns payment state.** Booking Service intentionally does not create a Payment table or foreign key.
- **Notification Service owns delivery records.** It stores denormalized alert and email data so alerts can be delivered asynchronously.
- **Chatbot Service has no SQL database.** Aria uses in-memory sessions and live service APIs; future versions can move sessions to Redis.

---

## 10. Entity Source Map

| Entity | Source File |
|--------|-------------|
| `User` | `AuthService.Domain/Entities/User.cs` |
| `RefreshToken` | `AuthService.Domain/Entities/RefreshToken.cs` |
| `PasswordResetToken` | `AuthService.Domain/Entities/PasswordResetToken.cs` |
| `RewardPointsLog` | `AuthService.Domain/Entities/RewardPointsLog.cs` |
| `Airport` | `FlightService.Domain/Entities/Airport.cs` |
| `Flight` | `FlightService.Domain/Entities/Flight.cs` |
| `Schedule` | `FlightService.Domain/Entities/Schedule.cs` |
| `Booking` | `BookingService.Domain/Entities/Booking.cs` |
| `Payment` | `PaymentService.Domain/Entities/Payment.cs` |
| `FlightAlert` | `NotificationService.Domain/Entities/FlightAlert.cs` |
| `NotificationLog` | `NotificationService.Domain/Entities/NotificationLog.cs` |

