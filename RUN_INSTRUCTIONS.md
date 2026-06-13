# How to Run YML-Hub on Your PC

## Prerequisites
- Python 3.8 or higher installed
- Virtual environment already set up (the `env` folder exists)

## Step-by-Step Instructions

### 1. Open Terminal/Command Prompt
- **Windows**: Press `Win + R`, type `cmd` or `powershell`, press Enter
- Navigate to the project folder:
  ```bash
  cd C:\Users\User\Downloads\YML-Hub\YMLHub
  ```

### 2. Activate Virtual Environment
- **Windows (PowerShell)**:
  ```powershell
  .\env\Scripts\Activate.ps1
  ```
- **Windows (Command Prompt)**:
  ```cmd
  env\Scripts\activate.bat
  ```

You should see `(env)` at the beginning of your command prompt when activated.

### 3. Create Environment File (if needed)
If you don't have a `.env` file, create one in the `YMLHub` folder with:
```
SECRET_KEY=django-insecure-your-secret-key-here-change-in-production
DEBUG=True
```

### 4. Run Database Migrations (if needed)
```bash
python manage.py migrate
```

### 5. Create a Superuser (Admin Account) - Optional
```bash
python manage.py createsuperuser
```
Follow the prompts to create an admin account.

### 6. Start the Development Server
```bash
python manage.py runserver
```

### 7. Access the Application
Open your web browser and go to:
- **Main site**: http://127.0.0.1:8000/
- **Admin panel**: http://127.0.0.1:8000/admin/

### 8. Stop the Server
Press `Ctrl + C` in the terminal to stop the server.

## Quick Start (All in One)
If you're already in the YMLHub folder with virtual environment activated:
```bash
python manage.py migrate
python manage.py runserver
```

## Troubleshooting

### "Module not found" errors
- Make sure the virtual environment is activated
- Install dependencies: `pip install -r requirements.txt`

### "SECRET_KEY not found" error
- Create a `.env` file in the YMLHub folder with `SECRET_KEY=your-secret-key`

### Port already in use
- Use a different port: `python manage.py runserver 8001`

### Database errors
- Run migrations: `python manage.py migrate`

