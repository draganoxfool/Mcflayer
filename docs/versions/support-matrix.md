# Support matrix

The matrix is the release contract. A version is only listed at a tier when the evidence in
`data/pc/common/tiers.json` matches the definition.

| Version | Protocol | Tier | Wired adapter | Evidence |
|---|---:|---:|---|---|
| 1.8.9 | 47 | 1 | `legacy` | Full Bot suite, golden codecs, live vanilla probes |
| 1.12.2 | 340 | 2 | `combat` | Data loaded, palette-section chunks, entity/block-change tests, login and settings round trips |
| 1.20.4 | 765 | 2 | `configuration` | Data loaded, configuration login, paletted chunks, global states, login/settings/chat round trips |
| 26.1 | 775 | 2 | `26` | Same as 1.20.4 plus fluid-count sections, world-state join and movement flags |

- **Tier 1** means the full Bot API and a real-server test.
- **Tier 2** means the protocol family is wired and the login/configuration exchange plus
  adapter and packet round trips are covered by the in-process harness. Full live play,
  anti-cheat and production-server gates are still open.
- **Tier 3** means data and codecs only.

The current release was validated without a live server for 1.12.2, 1.20.4 or 26.1. Do not treat
the Tier 2 label as a production anti-cheat guarantee.

## Adding a family

1. Vendor/fetch the data and add the family to `pyflayer.versions.ADAPTERS`.
2. Implement chunk decoding, block-state mapping and login/chat layout in the adapter.
3. Add unit tests for chunk boundaries, block/entity updates and packet round trips.
4. Run an actual server of that version, then update `tiers.json` and this table.

ViaVersion/ViaProxy is not a substitute for this matrix: it reports the proxy's protocol, not the
backend's. See [ViaVersion and proxies](viaversion.md).
