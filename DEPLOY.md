# 🚀 Deploy — PhonePe Pulse Analytics

Two ways to ship this: **Streamlit Community Cloud** (free, fastest) or any
server with Python.

---

## 1. Push to GitHub

From the project root (`phonepe/`):

```bash
git init
git add .
git commit -m "PhonePe Pulse analytics app"
git branch -M main
git remote add origin <paste your GitHub repository link here>
git push -u origin main
```

> **Repository:** `<paste your GitHub repository link here>`
>
> Create the empty repo on GitHub first (no README, no .gitignore — this project
> already has them), then paste its URL into the `git remote add origin` line.

**What gets pushed:** all `.py` files, `requirements.txt`, `.streamlit/config.toml`,
`.gitignore`, `README.md`, `DEPLOY.md`, `phonepe.db` (5.6 MB), the six CSVs in
`data/`, `assets/india_states.geojson` and `analysis/`. Total ≈ 12 MB — well
under GitHub's limits.

---

## 2. Deploy on Streamlit Community Cloud

1. Go to **[share.streamlit.io](https://share.streamlit.io)** and sign in with GitHub.
2. Click **New app**.
3. **Repository:** paste your GitHub repository URL
   (e.g. `https://github.com/<your-username>/phonepe-pulse`).
4. **Branch:** `main`
5. **Main file path:** `app.py`
6. *(Optional)* **Advanced settings → Secrets** — add an LLM key to enable the
   LLM question engine:
   ```toml
   OPENAI_API_KEY = "sk-..."
   ```
7. Click **Deploy**.

The app builds in ~2 minutes and gets a public URL like
`https://<your-app>.streamlit.app`.

> **Note:** if you put the project in a subfolder of the repo, set the main file
> path to that subfolder, e.g. `phonepe/app.py`.

---

## 3. Deploy anywhere else (Docker / VM)

```bash
pip install -r requirements.txt
streamlit run app.py --server.port 8501 --server.address 0.0.0.0
```

Or with Docker:

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -r requirements.txt
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

```bash
docker build -t phonepe-pulse .
docker run -p 8501:8501 phonepe-pulse
```

---

## 4. Post-deploy checklist

- [ ] App loads and the hero header shows the PhonePe lockup
- [ ] All six pages render (sidebar + Previous/Next)
- [ ] India map choropleth loads with state colours
- [ ] Currency shows in Indian format (₹ Cr / ₹ L)
- [ ] Question box answers a sample question
- [ ] Filters change the row count

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `phonepe.db` not found | Run `python build_db.py` (or commit the db) |
| Map is blank | Check `assets/india_states.geojson` is present |
| Question box says "couldn't map" | Rephrase, or set an LLM API key for free-form questions |
| Build fails on Cloud | Confirm `requirements.txt` is at the repo root (or the app's folder) |
