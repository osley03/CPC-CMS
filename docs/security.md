# Security and access

The frontend uses Django session cookies and CSRF checks on the same origin. The production service requires HTTPS. Staff and external representative sign-in requires a time-based authenticator code. Each accepted code is recorded so the same interval cannot be reused. Development seed accounts use a development-only exception. Account and address quotas limit repeated sign-in and email requests. Password changes invalidate existing sessions.

Backend queries scope complaints to the consumer, an authorised provincial role, the assigned complaints officer or an explicitly assigned specialist whose grant is still valid. Executive reports expose filtered aggregates. Technical administrators manage configuration and organisations. The supplier workspace exposes only the separately approved disclosure and its reply thread. Stakeholder records are scoped to authorised organisation memberships and provincial reviewers.

Evidence is stored under generated private names and withheld until malware scanning passes. The app checks file signatures, size and digest. Authenticated downloads use attachment disposition and recheck integrity. The application records the downloader and time. The scanner accepts a private ClamAV service configured by the operator. Never expose that service directly to the internet.

AI advisory is disabled unless an approved service URL, model name and approval identifier are configured. Staff supply a redacted excerpt with a specific task. The app records the model and proposal and requires a supervisor to mark it accepted for reference or discarded. The advisor cannot change a complaint state or send a response. The integration uses the Ollama chat endpoint described at https://docs.ollama.com/api/chat.

Application events record important case, publication, account, recall, document and report actions. They are protected from ordinary users through endpoint permissions. Database superuser tamper detection, consolidated event retention, external log shipping and independent security assessment remain required.
