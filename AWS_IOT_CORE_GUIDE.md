# AWS IoT Core integration

backend/iot_adapter.py is an optional paho MQTT adapter using TLS client
certificate, private key, and root CA files supplied outside the repository.
The local digital twin remains available without it. The explicit
publish_simulated_telemetry helper marks events as simulated; this does not
represent physical-device connectivity.

Topics:

- smartfulfill/robots/{robot_id}/telemetry
- smartfulfill/robots/{robot_id}/commands
- smartfulfill/robots/{robot_id}/acknowledgements

Telemetry and commands are schema-validated. Command IDs must be UUIDs,
timestamps timezone-aware and fresh, robot IDs syntactically valid, and only
the allowlisted command types/parameters are accepted. QoS 1 is used for
publish and acknowledgements are subscribed at QoS 1. A separate local SQLite
ledger, data/iot/command_ledger.sqlite, persists command-ID deduplication and
does not alter the application warehouse database.

This is an optional integration boundary; the current simulator does not
subscribe to remote commands or execute them against warehouse state. An
authorised-command execution policy, robot-specific AWS IoT policies, topic
ownership, and reconnect/replay handling must be reviewed before connecting
devices. The adapter rejects duplicate IDs and malformed acknowledgement
payloads.

Create unique device identities and certificate policies with least privilege.
Keep private keys outside the repository with restrictive filesystem
permissions. Do not share certificates across real robots. Unit tests use a
fake MQTT client and dummy test certificates only. No broker connection or
physical robot has been verified.
