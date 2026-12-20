# FrostGuard

FrostGuard is a Bathinda, Punjab pilot for exploring weather-based frost scores and crop advisories. The scoring model and advisory text are illustrative prototypes requiring agricultural expert validation. They are unsuitable for operational decisions.

## Pilot scope

The source of truth for villages, coordinates, crops and languages is [the central configuration](backend/config/pilot_config.json). The API and dashboard read it directly. Growth stages and scoring assumptions live in [crop profiles](backend/frost_engine/crop_profiles.json) and [scoring configuration](backend/frost_engine/scoring_config.json).

## Windows quick start

Install Python 3.12 and Node.js, then open PowerShell in the repository folder. Run these commands one at a time.

~~~powershell
python --version
node --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
cd frontend
npm install
cd ..
~~~

Run tests with the default live-weather setting and local storage. Weather tests use controlled responses and do not need a live forecast.

~~~powershell
$env:FROSTGUARD_WEATHER_MODE = "live"
$env:FROSTGUARD_AWS_MODE = "local"
$env:FROSTGUARD_TABLE = ""
$env:FROSTGUARD_SMS_ENABLED = "false"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
~~~

If Node.js is installed, run the dashboard logic tests too.

~~~powershell
node --test tests/frontend.test.cjs
~~~

Start the backend in the first PowerShell window. This example uses deterministic simulated weather and needs no AWS credentials:

~~~powershell
$env:FROSTGUARD_WEATHER_MODE = "simulated"
$env:FROSTGUARD_AWS_MODE = "local"
$env:FROSTGUARD_TABLE = ""
$env:FROSTGUARD_SMS_ENABLED = "false"
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
~~~

In a second PowerShell window, start the Vite dashboard:

~~~powershell
cd frontend
npm run dev -- --host 127.0.0.1
~~~

Open the Vite URL shown in that window (normally http://127.0.0.1:5173). The API documentation is at http://127.0.0.1:8000/docs. The Vite proxy forwards `/api` requests to the backend. Register a demo farmer, choose the village, crop and stage, retrieve weather, and calculate an assessment. Switch advisory languages, inspect history and submit feedback. The API documentation is at http://127.0.0.1:8000/docs.

Press Ctrl+C to stop. To request Open-Meteo forecasts, set FROSTGUARD_WEATHER_MODE to "live" before starting the server. The service returns clearly labelled simulated data if the live request fails. Local records are held in memory and disappear when the process stops. Use fictional farmer details for demos.

The default weather mode is `live`. The `simulated` mode generates synthetic weather. The example environment file is a reference and is not loaded automatically. Set variables in the PowerShell window used to start the application.

To run the suite from a shell in simulated mode, use the following commands. Forecast tests explicitly select live mode with mocked HTTP responses. Earlier versions of the tests could fail when simulated mode bypassed the mock forecast.

~~~powershell
$env:FROSTGUARD_WEATHER_MODE = "simulated"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:FROSTGUARD_WEATHER_MODE = "live"
~~~

Calculating an assessment displays the weather snapshot used for its score. Retrieving weather on its own shows a new preview and clears the previous assessment.

## Audio and SMS

The local voice endpoint reports that Polly is unavailable in local mode. The frontend uses browser-native speech when available and labels it as browser-generated. It produces no MP3. Polly support in this project covers English and Hindi. Punjabi returns an explicit unsupported status.

SMS requires an opted-in farmer with an E.164 phone number and an explicit request. Simulated assessments cannot trigger SMS. The application records one attempt per farmer, village, crop, stage, language and local retrieval date. A duplicate request returns a duplicate status. SNS acceptance does not confirm handset delivery.

## AWS deployment

The [SAM template](infra/template.yaml) is the deployment source. It defines the API, Lambda function, DynamoDB table and six-hour schedule. The schedule is enabled in the template and can incur charges after deployment. SMS is disabled by default. Review the template and estimated costs with your AWS administrator before deploying.

Install the AWS CLI and SAM CLI from their official installers. Use your organization's approved AWS account and deployment process. From the repository root, an authorized operator can run:

~~~powershell
sam validate --template-file infra/template.yaml
sam build --template-file infra/template.yaml
sam deploy --guided --template-file .aws-sam/build/template.yaml
~~~

The guided deployment prompts for a stack name and region. The stack output ApiUrl is the dashboard base URL. Check the deployed health endpoint and perform an approved test with fictional data. Deployment and cloud service behavior require a real AWS account and have not been verified in this workspace. Consult your AWS administrator for IAM and CORS configuration before deployment.

The template enables AWS mode and supplies the table name. SMS remains disabled unless an authorized operator deliberately enables it. Real SMS can incur charges and requires SNS account setup. Avoid using real farmer data until the team has completed its privacy and access review. The pilot has no application authentication.

## Verification

The automated suite exercises the API journey for all three configured villages, scoring, translations, simulated fallback, persistence adapters, notification deduplication and scheduled processing. AWS calls in tests use fakes. Dashboard logic tests use a simulated DOM. See [verification results](docs/test-results.md) for the latest browser and live-weather limitations. Real DynamoDB, Polly, SNS, API Gateway, Lambda and EventBridge have not been tested here.

See [the API guide](docs/api.md) for endpoint details. The historical team handovers remain in docs.
