# Security

Treat untrusted manifests as untrusted configuration. Review listed paths before running checks, work in a directory containing only release assets, and never run against directories with secrets. Do not run with elevated rights. Dataset checks do not access network sources or evaluate privacy/security/legal compliance. Avoid concurrent writers.

If the repository has GitHub private vulnerability reporting enabled, use that feature to report potential vulnerabilities privately. Otherwise, open a general issue describing the category of issue without confidential details, credentials, exploit steps, or real data, and request a private follow-up from the maintainer. Do not post secret-bearing logs or private datasets.
