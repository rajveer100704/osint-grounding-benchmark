# Deployment & Live Link Setup Guide

This guide provides exact step-by-step instructions to deploy both presentation layers of the **OSINT Grounding Benchmark** to get live, public URLs for recruiters and researchers.

---

## Architecture Overview

```
                      GitHub Repository (rajveer100704/osint-grounding-benchmark)
                                             │
             ┌───────────────────────────────┴───────────────────────────────┐
             ▼                                                               ▼
    Primary Experience                                              Secondary Experience
    GitHub Pages Case Study                                         Streamlit Interactive Explorer
    https://rajveer100704.github.io/osint-grounding-benchmark/       https://osint-grounding-benchmark-100704.streamlit.app
```

---

## 1. Deploying the Research Case Study (GitHub Pages)

The static case study lives in the `/docs` directory (`docs/index.html` and `docs/style.css`).

### Step-by-Step Setup:
1. Push your repository to GitHub:
   ```bash
   git add .
   git commit -m "feat: add case study web page and streamlit interactive explorer"
   git push origin main
   ```
2. Open your repository on GitHub: `https://github.com/rajveer100704/osint-grounding-benchmark`
3. Click on **Settings** (top navigation tab).
4. In the left sidebar, under **Code and automation**, click **Pages**.
5. Under **Build and deployment**:
   - **Source:** Select `Deploy from a branch`.
   - **Branch:** Select `main` and set folder to `/docs`.
   - Click **Save**.
6. GitHub Pages will build and deploy the site in ~60 seconds.
7. Your live URL will be:
   👉 **`https://rajveer100704.github.io/osint-grounding-benchmark/`**

---

## 2. Deploying the Interactive Benchmark Explorer (Streamlit Community Cloud)

The Streamlit app is entrypoint `app.py` in the root directory. It requires **0 environment variables and 0 API keys** because it reads from the frozen presentation dataset (`benchmark/public/`).

### Step-by-Step Setup:
1. Go to **[share.streamlit.io](https://share.streamlit.io/)** (Streamlit Community Cloud).
2. Sign in with your GitHub account (`rajveer100704`).
3. Click **New app** (top right button).
4. Fill in the app deployment fields:
   - **Repository:** `rajveer100704/osint-grounding-benchmark`
   - **Branch:** `main`
   - **Main file path:** `app.py`
   - **App URL (Custom Subdomain):** `osint-grounding-benchmark` (or leave default)
5. Click **Deploy!**
6. Streamlit Cloud will install dependencies from `requirements.txt` and launch your app.
7. Your live Streamlit URL will be:
   👉 **`https://osint-grounding-benchmark-100704.streamlit.app`**

---

## 3. Verification Checklist

- [x] `docs/index.html` and `docs/style.css` rendered cleanly on GitHub Pages
- [x] `app.py` runs without API keys or secrets on Streamlit Cloud
- [x] `results/public_summary.json` serves as the single source of truth for scale and metrics
- [x] `README.md` top header buttons correctly link to both live URLs
