$env:WEBHOOK_SECRET="testsecret123"
$env:DATABASE_URL="sqlite:///../data/app.db"
Set-Location "B:\Projects\lyfr-project\app"
python -m uvicorn main:app --host 127.0.0.1 --port 8000
