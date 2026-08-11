# Tutorial market dashboard

This dashboard is a viewer, not another data pipeline. It asks the tutorial FastAPI service for
prices and measurements in the same format used by Command Center. It does not connect directly to
the published tables or calculate the measurements again.

It also asks the API which branch is running. The production API displays `PRODUCTION`; the
development API displays a highlighted `DEVELOPMENT PREVIEW` banner. Main Sequence assigns that
branch before the API starts. The dashboard cannot choose or change the API's environment.

For local development, start FastAPI on port 8001 and then run:

```bash
uv run --env-file .env streamlit run dashboards/tutorial_price_dashboard/app.py
```

The default API base URL is `http://127.0.0.1:8001`. Set `TUTORIAL_API_BASE_URL` to the released
FastAPI root when running the dashboard against a deployed API.

The tutorial publishes this dashboard once from `main` and keeps it on that known version. The two
FastAPI releases are allowed to follow later tested updates automatically. One stable dashboard
can therefore compare the production and development APIs without changing at the same time.
