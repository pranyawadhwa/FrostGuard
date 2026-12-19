# FrostGuard

A Bathinda, Punjab crop frost early-warning pilot. This foundation provides a FastAPI backend for three configured villages. The frontend and frost engine are separate team responsibilities.

## Pilot scope

| Village | Census ID | Latitude | Longitude |
| --- | --- | --- | --- |
| Goniana Kalan | 035749 | 30.3419 | 74.9487 |
| Gill Patti | 035740 | 30.27535 | 74.94087 |
| Bhucho Kalan | 035734 | 30.2376 | 75.0816 |

These are representative points, not surveyed boundaries. Crops are Wheat, Mustard and Potato. English is primary, with Hindi and Punjabi alternatives. Edit the versioned configuration deliberately when expanding the pilot.

## Windows setup

Install Python 3.12 from python.org and open PowerShell in this folder. Run each command in order.

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

The first command shows the installed Python version. The second creates a project-only environment. The third installs the packages listed in requirements.txt. The fourth runs the tests. The last starts the local server. Open http://127.0.0.1:8000/docs for interactive API documentation. Press Ctrl+C to stop the server.

Try http://127.0.0.1:8000/api/weather/035749 in your browser. Open-Meteo needs an internet connection. If it fails, the response explicitly says simulated.

See [the command guide](docs/commands.md) for command explanations and [test results](docs/test-results.md) for verification.

## Project map

- backend/main.py contains the API routes.
- backend/config/pilot_config.json contains the pilot settings.
- backend/weather contains fetching, parsing and snapshot storage.
- backend/api contains request and response models.
- backend/storage contains memory and DynamoDB storage adapters.
- infra/template.yaml is the AWS SAM template.
- tests contains automated tests.
- docs/api.md contains the team contract and handover notes.
- frontend, frost_engine and notifications are reserved for team integration.

## AWS voice, SMS and database

The SAM template creates the DynamoDB table and grants the Lambda execution role only the DynamoDB, Polly synthesis and SNS publish actions it needs. AWS keys must never be added to this repository or frontend. The default local configuration (`FROSTGUARD_AWS_MODE=local`) does not call AWS, create fake audio, or claim SMS delivery.

Amazon Polly can generate MP3 audio for English and Hindi; Punjabi is returned as explicitly unsupported because Polly has no Punjabi voice. Enable real SMS only by setting both `FROSTGUARD_AWS_MODE=aws` and `FROSTGUARD_SMS_ENABLED=true` in the deployed environment after SNS setup. See [the API guide](docs/api.md) for setup and response details.

## Deployment preparation

The SAM template defines a Lambda function, HTTP API Gateway, DynamoDB and a disabled EventBridge schedule. SAM can build with `sam build --template-file infra/template.yaml`. Deployment requires an AWS account and authorization. The template uses a table name environment variable and a generated execution role. Polly and SNS are planned integrations. Voice and SMS routes currently return text or record a request only. No AWS deployment or message delivery is implied.

Local storage is in memory and clears when the server stops. AWS storage uses DynamoDB when FROSTGUARD_TABLE is set. The pilot API has no user authentication and should remain private until access controls and privacy handling are agreed. Do not use real farmer details in public demos.
