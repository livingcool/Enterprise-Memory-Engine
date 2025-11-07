Write-Output "Starting EME Celery Worker..."

# Set the Python path to include the current directory
$env:PYTHONPATH = (Get-Location).Path

# Run the celery worker
# -A: Specify the app instance
# -l: Log level
# -P: Concurrency pool (solo is good for development)
# We use `cmd /c` to run it in a CMD-compatible shell, which is often more stable for Celery
cmd /c "celery -A app.tasks.celery_app worker --loglevel=info -P solo"