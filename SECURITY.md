# Security policy

## Supported use

DRAGON is a local development, planning, and exercise workspace. It is not certified for emergency response, dispatch, public alerting, healthcare, or other safety-critical use. Do not rely on it as the authoritative incident record or sole communications channel.

## Deployment boundary

- The supported server binds to `127.0.0.1` only.
- There is no authentication, authorization, tenant isolation, TLS termination, or hardened multi-user mode.
- Do not change the bind address or place the application behind a public reverse proxy.
- Use synthetic or de-identified information. Avoid personal details, medical details, protected information, and credentials.
- Local JSON storage is not an immutable or tamper-evident audit system.

## Reporting

Do not publish secrets, personal information, or exploitable details in a public issue. Report suspected vulnerabilities privately to the repository owner using GitHub's private vulnerability reporting channel when available. Include affected version/commit, impact, and safe reproduction steps.

## Security controls in this implementation

- Standard-library-only runtime.
- Loopback binding enforced by configuration validation.
- Strict loopback Host-header allowlist to reduce DNS-rebinding exposure.
- Same-origin check for browser mutations when an Origin header is present.
- JSON content-type enforcement and request size limits.
- Strict field allowlists and bounded text validation.
- Static asset allowlist rather than arbitrary filesystem paths.
- Atomic state-file replacement and refusal to silently reset corrupt state.
- Security headers and no external browser assets.
