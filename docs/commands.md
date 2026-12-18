# Command guide

Run commands from the repository folder in PowerShell.

- `python --version` prints the installed Python version.
- `python -m venv .venv` creates an isolated Python environment in the project.
- `.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt` installs the backend packages into that environment.
- `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` finds and runs tests. The verbose flag prints each test name.
- `.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload` starts the API and restarts it when Python files change.
- `sam build --template-file infra/template.yaml` prepares deployment files using the SAM CLI. Install SAM first. This command does not deploy to AWS.
- `git status` shows local changes and the current branch.
- `git pull` fetches and merges changes from the branch's configured remote. Commit or safely save local changes first.
- `git remote -v` displays the repository URLs configured for fetching and pushing.

The Open-Meteo forecast fields are described in the [forecast documentation](https://open-meteo.com/en/docs). The API contract is in [api.md](api.md).
