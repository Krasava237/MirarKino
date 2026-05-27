# MirarKino

MirarKino is a React + Flask movie site. The Flask backend uses the bundled
SQLite database at `backend/instance/movies.db`.

## Run backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

The API will run at `http://localhost:5000`.

## Run frontend

Open a second terminal:

```powershell
npm install
npm start
```

The site will run at `http://localhost:3000`.

## Useful checks

```powershell
curl http://localhost:5000/api/movies
curl http://localhost:5000/api/clips/local
```
