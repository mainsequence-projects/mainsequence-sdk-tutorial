# Tutorial market dashboard

This Streamlit resource is an API consumer. It deliberately does not import `APIDataNode` or read
the published tables directly. It calls the same `core.tabular_frame@v1` FastAPI routes that the
Command Center Adapter From API connection uses.

It also reads the API's `/deployment-context` teaching diagnostic. A released main API displays a
`PRODUCTION` caption; a released development API displays a highlighted `DEVELOPMENT PREVIEW`
banner. The API receives its ProjectBranch context from the backend and accepts no environment
selector from this dashboard.

For local development, start FastAPI on port 8001 and then run:

```bash
uv run --env-file .env streamlit run dashboards/tutorial_price_dashboard/app.py
```

The default API base URL is `http://127.0.0.1:8001`. Set `TUTORIAL_API_BASE_URL` to the released
FastAPI root when running the dashboard against a deployed API.

The tutorial creates this dashboard release only on `main` with automatic deployment disabled. It
creates automatic FastAPI releases on both `main` and `development`, so this one frozen consumer can
compare the two evolving APIs.
