# ViaVersion and proxies

ViaVersion, ViaBackwards and ViaProxy translate protocols in front of the server. mcflayer does not
detect the backend version and does not implement translation itself.

When a proxy is in front of the server, `version="auto"` trusts the protocol number in the status
ping and loads the adapter for **that** protocol. The proxy must therefore present a version whose
family mcflayer implements (currently 1.8.9, 1.12.2, 1.20.4 or 26.1). A proxy reporting a
translated modern protocol while speaking an older backend may still produce the usual translation
quirks; measure that deployment rather than treating the support matrix as a backend guarantee.

The supported approach remains one adapter per family. A proxy can be used as an operational
stopgap, not as evidence for a higher tier.
