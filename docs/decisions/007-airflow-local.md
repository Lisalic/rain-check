# Airflow on one machine

**Decision and reason.** Managed Airflow bills by the hour whether or not anything runs. Tasks only call commands that also work by hand.

**Downside.** One machine is a single point of failure, acceptable for a simulation.
