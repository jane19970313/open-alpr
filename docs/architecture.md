# Architecture

The first release is one Python application with clear module boundaries, not a set of microservices.

- ANPR receives images/video frames and emits plate observations.
- Parking owns vehicle records, memberships, parking sessions and fee calculations.
- Access makes entry/exit authorization decisions and applies safety policy.
- Hardware communicates with cameras, barriers, displays and vehicle sensors.
- Backend provides the API, persistence and integrations.
- Admin provides the operator-facing web interface.

ANPR must never open a barrier directly. Access combines recognition with parking and safety state before requesting a hardware action. Core site operation is designed to continue without internet access.
