# Sloth SLO demo

```
slos/*.yml --(sloth)--> prometheus/rules/*.yml --> Prometheus --> Alertmanager --> demo-app log
                        loadgen --> demo-app /metrics --^    \--> Grafana
```

## Start

```sh
docker compose up -d
docker compose ps -a     # sloth should show "Exited (0)": it only generates rules
```

| What | URL |
|---|---|
| Grafana SLO dashboard (no login) | http://localhost:3000 |
| Prometheus alerts | http://localhost:9090/alerts |
| Alertmanager | http://localhost:9093 |
| Demo app | http://localhost:8080 |

Wait 2-3 minutes for the first data.

## Cause an incident

```sh
# Half of all requests fail
curl -X POST 'localhost:8080/chaos?error_rate=0.5'

# Watch notifications arrive (typically within a few minutes)
docker compose logs -f demo-app

# Or make 60% of requests slow, to break the latency SLO
curl -X POST 'localhost:8080/chaos?slow_rate=0.6'

# Recover
curl -X POST 'localhost:8080/chaos?error_rate=0.001&slow_rate=0.002'
```

Alerts look at several time windows, so they fire later the longer the demo has been
healthy, and can take 30 minutes or more to clear after recovery (ticket alerts take hours).
`docker compose down -v` resets everything.

## Change an SLO

Edit `slos/demo-app.yml`, then:

```sh
docker compose run --rm sloth
curl -X POST localhost:9090/-/reload
```

## Concepts

- **SLI**: the measurement, bad events / total events.
- **SLO**: the target, e.g. 99.5% good over 30 days.
- **Error budget**: what the target allows to fail: 0.5% of requests.
- **Burn rate**: how fast the budget is being spent. At 1 it lasts exactly 30 days.
- **Page / ticket**: Sloth generates both. Page means fast burn, act now; ticket means slow burn, fix in working hours.

## Using it for a real service

1. Copy `slos/demo-app.yml` and point the two queries at your own metrics.
2. Set the objective from what users need and what the service achieves today.
3. Run `sloth generate` in CI and ship the rules to your Prometheus
   (on Kubernetes, Sloth can also run as an operator).
4. Route `sloth_severity="page"` to on-call and `"ticket"` to your backlog.

This stack has no authentication and is only for local use.
