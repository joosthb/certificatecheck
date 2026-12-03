# Experiment: Safari & certificaten van een private CA

Vraag: hoe gaat Safari (macOS) om met servercertificaten van een **zelf geïmporteerde private CA**,
in het bijzonder de maximale looptijd van **825 dagen** (Apple support 103769)?

Achtergrond:
- **825 dagen** (iOS 13 / macOS 10.15): geldt voor *alle* TLS-servercerts, ook van door gebruiker/beheerder
  toegevoegde CA's, mits uitgegeven op of na 1 juli 2019 (afgemeten aan `notBefore`).
- **398 dagen** (sinds 1 sept 2020, Apple support 102028): geldt alleen voor publiek vertrouwde CA's;
  user-/admin-added roots zijn uitgezonderd. Testcases 02/03 controleren dat.

## Bestanden

| Bestand | Doel |
|---|---|
| `gen_certs.sh` | Maakt `certs/ca.pem` (private root) + 16 testcertificaten. `FRESH_CA=1` voor een nieuwe CA. |
| `serve.py` | HTTPS-server per cert op poort 8401–8416, overzicht op poort 8400 (http én https) |
| `precheck.swift` | Evalueert alle certs met Apple's SecTrust-API (CA als custom anchor), zonder import. |

## Stappen

1. Certificaten maken (al gedaan; opnieuw kan altijd):
   ```bash
   ./gen_certs.sh
   ```
2. CA importeren en vertrouwen (vraagt om je wachtwoord). Login-keychain, alleen voor jouw gebruiker:
   ```bash
   security add-trusted-cert -r trustRoot -k ~/Library/Keychains/login.keychain-db certs/ca.pem
   ```
   Of via Sleutelhangertoegang: sleep `certs/ca.pem` erin → dubbelklik → *Vertrouw* → *Altijd vertrouwen*.
3. Server starten:
   ```bash
   python3 serve.py
   ```
4. Open http://localhost:8400/ (of https://localhost:8400/) in Safari en klik elke link aan. Noteer de melding
   (en via *Toon details → certificaat bekijken* de exacte reden).
5. Opruimen na afloop:
   ```bash
   security delete-certificate -c "Cert-Experiment Private Root CA" ~/Library/Keychains/login.keychain-db
   ```

Tip: Safari onthoudt per site een eventuele "Bezoek toch"-uitzondering. Gebruik voor een schone meting een
privévenster, of maak nieuwe certs (`FRESH_CA=1 ./gen_certs.sh`, dan de nieuwe CA opnieuw importeren).

## Testcases en voorcontrole

Voorcontrole = `swift precheck.swift` (2026-12-03, macOS 26.6.2). De kolom *Safari* vul je zelf in.

| Poort | Cert | Looptijd / eigenschap | Voorcontrole (SecTrust) | Safari |
|---|---|---|---|---|
| 8401 | 01_d397 | 397 d | vertrouwd | |
| 8402 | 02_d398 | 398 d | vertrouwd | |
| 8403 | 03_d399 | 399 d (boven publieke limiet) | vertrouwd | |
| 8404 | 04_d824 | 824 d | vertrouwd | |
| 8405 | 05_d825 | 825 d (precies de grens) | vertrouwd | |
| 8406 | 06_d826 | 826 d | **geweigerd**: not standards compliant | |
| 8407 | 07_d1095_3jr | 3 jaar | **geweigerd**: not standards compliant | |
| 8408 | 08_d3650_10jr | 10 jaar | **geweigerd**: not standards compliant | |
| 8409 | 09_legacy_20190630 | notBefore 30-06-2019, ~10,5 jaar | vertrouwd (vóór ingangsdatum regel) | |
| 8410 | 10_legacy_20190701 | notBefore 01-07-2019, ~10,5 jaar | **geweigerd**: not standards compliant | |
| 8411 | 11_nosan | geen SubjectAltName | **geweigerd**: name does not match | |
| 8412 | 12_noeku | geen ExtendedKeyUsage | **geweigerd**: not permitted for this usage | |
| 8413 | 13_rsa1024 | RSA-1024 | **geweigerd**: broken key size | |
| 8414 | 14_sha1 | SHA-1 handtekening | **geweigerd**: broken signature algorithm | |
| 8415 | 15_expired | verlopen | **geweigerd**: expired | |
| 8416 | 16_notyetvalid | nog niet geldig | **geweigerd**: expired | |

Alle certs hebben SAN `DNS:localhost, IP:127.0.0.1`, EKU `serverAuth` en RSA-2048/SHA-256 tenzij anders vermeld;
starttijd is gisteren 00:00 UTC zodat de looptijd exact in hele dagen is.
