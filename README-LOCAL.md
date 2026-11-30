# Veloskyra Airlines — Local Setup & Run Guide

Complete guide to set up this project on a **fresh Windows machine** and run it fully through **VS Code**.

---

## 📦 Prerequisites — Install These First

### 1. .NET SDK 10
👉 https://dotnet.microsoft.com/download

Verify: `dotnet --version` should print `10.x.x`

---

### 2. Node.js LTS (v20+) + npm
👉 https://nodejs.org

Verify: `node --version` and `npm --version`

---

### 3. Angular CLI
Open any terminal and run:
```bash
npm install -g @angular/cli
```
Verify: `ng version`

---

### 4. Python 3.10+
👉 https://www.python.org/downloads/

> ✔ During install, check **"Add Python to PATH"**

Verify: `python --version`

---

### 5. SQL Server Express (Free)
👉 https://www.microsoft.com/en-us/sql-server/sql-server-downloads

- Choose the **Express** edition
- During install, pick **Windows Authentication** mode
- Note the instance name — it must be `SQLEXPRESS`
  - Full server name: `.\SQLEXPRESS`

> No manual database creation needed — EF Core auto-creates all 5 databases on first run.

---

### 6. RabbitMQ (Message Broker)
You need **Erlang** first, then RabbitMQ:

**Step 1 — Install Erlang:**
👉 https://www.erlang.org/downloads  
*(pick the Windows installer)*

**Step 2 — Install RabbitMQ:**
👉 https://www.rabbitmq.com/docs/install-windows

After install, RabbitMQ runs as a **Windows service** on port `5672`.  
Verify it's running: open `services.msc` → find **RabbitMQ**

> Management UI (optional): http://localhost:15672  `guest` / `guest`

---

## 🛠 VS Code — Recommended Extensions

When you open this folder in VS Code, it will prompt you to install recommended extensions.  
Click **"Install All"** or install manually:

| Extension | Purpose |
|---|---|
| C# Dev Kit (`ms-dotnettools.csdevkit`) | .NET backend debugging |
| Python (`ms-python.python`) + Debugpy | Chatbot service |
| Angular Language Service | Frontend templates |
| REST Client | Test `.http` files |
| ESLint + Prettier | Code formatting |

---

## 📥 First-Time Setup on a New Machine

### Step 1 — Clone / Copy the project
```
d:\flight booking system\AirlineApp\
```

### Step 2 — Restore .NET packages
Open the VS Code **integrated terminal** (`Ctrl + \``) and run:
```bash
dotnet restore AirlineApp.slnx
```

### Step 3 — Install npm packages for both portals
```bash
cd AdminPortal
npm install
cd ../PassengerPortal
npm install
cd ..
```

### Step 4 — Install Python packages for the chatbot
```bash
cd ChatbotService.API
pip install -r requirements.txt
cd ..
```

### Step 5 — Start SQL Server and RabbitMQ
Open **Services** (`Win + R` → `services.msc`):
- Find **SQL Server (SQLEXPRESS)** → right-click → Start
- Find **RabbitMQ** → right-click → Start

Or from an **Admin terminal**:
```bash
net start MSSQL$SQLEXPRESS
net start RabbitMQ
```

---

## ▶ Running the Project in VS Code

### Option A — Run Each Service Individually (Recommended)
Use **Terminal → Run Task** (`Ctrl+Shift+P` → "Run Task"):

| Task Name | What it starts | Port |
|---|---|---|
| `Run: AuthService` | Auth microservice | 5228 |
| `Run: FlightService` | Flight microservice | 5090 |
| `Run: BookingService` | Booking microservice | 5122 |
| `Run: PaymentService` | Payment microservice | 5180 |
| `Run: NotificationService` | Notification microservice | 5137 |
| `Run: ApiGateway` | Ocelot API Gateway | 5049 |
| `Run: ChatbotService (Aria)` | Python AI chatbot | 8000 |
| `Run: AdminPortal` | Angular Admin UI | 4200 |
| `Run: PassengerPortal` | Angular Passenger UI | 4201 |

Each service gets its **own dedicated terminal panel** inside VS Code.

### Option B — Start Everything at Once
Run Task → **`Start: All Services`** — launches all 9 services in parallel.

### Option C — Debug with Breakpoints
Use the **Run & Debug** panel (`Ctrl+Shift+D`):
- Select any service from the dropdown → press **F5**
- Or use compound **`🔍 Debug: All Backend Services`** to debug all at once

---

## 🌐 Service URLs

| App | URL |
|---|---|
| **Admin Portal** | http://localhost:4200 |
| **Passenger Portal** | http://localhost:4201 |
| API Gateway | http://localhost:5049 |
| Auth Service (Swagger) | http://localhost:5228/scalar/v1 |
| Flight Service (Swagger) | http://localhost:5090/scalar/v1 |
| Booking Service (Swagger) | http://localhost:5122/scalar/v1 |
| Payment Service (Swagger) | http://localhost:5180/scalar/v1 |
| Notification Service (Swagger) | http://localhost:5137/scalar/v1 |
| Chatbot Health | http://localhost:8000/health |
| RabbitMQ UI | http://localhost:15672 |

---

## ⚙ Configuration Notes

All connection strings use `.\SQLEXPRESS` — this works on **any Windows machine** regardless of its computer name.

If your SQL Server instance has a **different name** (e.g. `MSSQLSERVER` or `LAPTOP-XYZ\SQLEXPRESS`), update the `ConnectionStrings.DefaultConnection` in each service's `appsettings.json`:

| Service | File |
|---|---|
| AuthService | `AuthService.API/appsettings.json` |
| FlightService | `FlightService.API/appsettings.json` |
| BookingService | `BookingService.API/appsettings.json` |
| PaymentService | `PaymentService.API/appsettings.json` |
| NotificationService | `NotificationService.API/appsettings.json` |

Change `.\SQLEXPRESS` to your actual instance, e.g.:
```json
"Server=.\\MSSQLSERVER;Database=AIRLINE_AUTH;..."
```

---

## 🐛 Troubleshooting

**❌ `dotnet: command not found`**  
Install .NET SDK 10 and restart VS Code / terminal.

**❌ DB connection error on startup**  
- Check SQL Server is running: `services.msc` → SQL Server (SQLEXPRESS)
- Check the instance name matches `.\SQLEXPRESS` in `appsettings.json`

**❌ RabbitMQ connection errors (services still start)**  
Services have built-in retry logic — they will reconnect once RabbitMQ comes up. Ensure RabbitMQ is running in `services.msc`.

**❌ `uvicorn: command not found`**  
Run `pip install -r ChatbotService.API/requirements.txt` and ensure Python is on PATH.

**❌ Angular portal doesn't compile**  
Run `npm install` inside `AdminPortal/` and `PassengerPortal/` folders.

**❌ Port already in use**  
Find and kill the process using the port:
```bash
netstat -ano | findstr :5049
taskkill /PID <PID> /F
```
