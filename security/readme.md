## SOURCES
- CVE: Common Vulnerabilities and Exposures - database where all known vuln for azure, kong, python etc everything resported. CVE helps you identify publicly reported vulnerabilities in specific components.
- OWASP tells you that vulnerable and outdated software components are an application security risk.
- SonarCloud or Defender for Cloud can help identify affected code, dependencies, or infrastructure, depending on their scanning capabilities.
- MITRE ATT&CK explains attacker techniques

Key Takeaway

OWASP = What types of security weaknesses should I prevent?

CVE = What specific, publicly known vulnerabilities affect the software I'm using?
### Remember:
> Trust Boundary changes... Attack invited  
- Vulnerability: A weakness exists.
- Threat: Someone or something could exploit it.
- Risk: The likelihood and potential impact of that exploitation.
- Exploit – The technique used to attack a vulnerability.
There are also several forms of exploits:

1. Remote exploits are attacks launched from outside the system.
2. Local exploits require some access to the system.
3. Zero-day exploits target unknown or unpatched vulnerabilities.

>  prioritizing software updates and patching. To the extent possible, the team should also automate this activity so as to ensure systems and endpoints are as up to date and secure as possible.

**ZERO DAY VULNERABILITY: Hacker knows u don't**: The term “zero-day” is used because the software vendor was unaware of their software vulnerability, and they’ve had “0” days to work on a security patch or an update to fix the issue; meanwhile it is a known vulnerability to the attacker.

## Why Vuln exists?
- Design flaws – weaknesses introduced during system design or development, such as coding errors, insecure architecture, or hardware design issues.
- Deployment and configuration issues – vulnerabilities that emerge from how technology is implemented, including misconfigurations, insecure integrations, or incompatible systems.

While vulnerabilities can exist anywhere, they most commonly appear in areas such as:

- Applications – web and mobile applications often contain vulnerabilities related to input validation, authentication, or insecure APIs.
- Operating systems and software – outdated or unpatched components can expose systems to known vulnerabilities.
- Network infrastructure – misconfigured firewalls, open ports, or exposed services can create entry points for attackers.
- Cloud services and configurations – misconfigured storage buckets, excessive permissions, or poorly defined access policies are common cloud security weaknesses.
[GOOD DOCS - SPLUNK](https://www.splunk.com/en_us/blog/learn/vulnerability-types.html)
