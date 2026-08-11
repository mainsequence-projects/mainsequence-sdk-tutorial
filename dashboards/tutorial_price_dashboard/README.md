# Tutorial price dashboard

This dashboard is a consumer of the tutorial's published `DailyPrice` table. It
does not create or update prices. The scheduled DataNode publishes the data;
this Streamlit app reads the same governed rows used by the terminal script and
the FastAPI consumer.

The Main Sequence release workflow discovers `app.py` in this directory and
shows this README with the deployed dashboard. Both the dashboard resource and
its release must use an image built from the same immutable Git commit.

To run the dashboard locally from the tutorial Project:

```bash
uv run --env-file .env streamlit run \
  dashboards/tutorial_price_dashboard/app.py
```
