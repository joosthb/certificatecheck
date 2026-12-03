#!/usr/bin/env bash
# Genereert een private test-CA en een set servercertificaten met verschillende
# looptijden/eigenschappen, om te testen hoe Safari (macOS) ermee omgaat.
#
# Gebruik:  ./gen_certs.sh            (bestaande CA blijft behouden)
#           FRESH_CA=1 ./gen_certs.sh (ook een nieuwe CA)
set -euo pipefail
cd "$(dirname "$0")"

OPENSSL="${OPENSSL:-openssl}"
OUT=certs
mkdir -p "$OUT"

# ---------- CA ----------
if [[ "${FRESH_CA:-0}" == 1 || ! -f "$OUT/ca.key" ]]; then
  echo "== Nieuwe private CA aanmaken"
  "$OPENSSL" req -x509 -new -newkey rsa:3072 -nodes -sha256 \
    -keyout "$OUT/ca.key" -out "$OUT/ca.pem" -days 3650 \
    -subj "/CN=Cert-Experiment Private Root CA $(date +%Y%m%d)" \
    -addext "basicConstraints=critical,CA:TRUE" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" \
    -addext "subjectKeyIdentifier=hash"
fi

# ---------- leaf-helper ----------
# leaf <naam> <not_before> <not_after> [opties...]
#   opties: nosan | noeku | rsa1024 | sha1
leaf() {
  local name=$1 nb=$2 na=$3; shift 3
  local keybits=2048 md=sha256 san="DNS:localhost,IP:127.0.0.1" eku="serverAuth"
  for o in "$@"; do
    case $o in
      nosan)   san="" ;;
      noeku)   eku="" ;;
      rsa1024) keybits=1024 ;;
      sha1)    md=sha1 ;;
    esac
  done

  local ext="$OUT/$name.ext"
  {
    echo "basicConstraints=critical,CA:FALSE"
    echo "keyUsage=critical,digitalSignature,keyEncipherment"
    [[ -n $eku ]] && echo "extendedKeyUsage=$eku"
    [[ -n $san ]] && echo "subjectAltName=$san"
    echo "subjectKeyIdentifier=hash"
    echo "authorityKeyIdentifier=keyid"
  } > "$ext"

  "$OPENSSL" req -new -newkey "rsa:$keybits" -nodes -keyout "$OUT/$name.key" \
    -out "$OUT/$name.csr" -subj "/CN=localhost/O=Cert-Experiment/OU=$name" 2>/dev/null
  "$OPENSSL" x509 -req -in "$OUT/$name.csr" -CA "$OUT/ca.pem" -CAkey "$OUT/ca.key" \
    -set_serial "0x$(openssl rand -hex 16)" -"$md" \
    -not_before "$nb" -not_after "$na" \
    -extfile "$ext" -out "$OUT/$name.pem" 2>/dev/null \
    || { echo "!! $name: ondertekenen mislukt"; return; }
  rm -f "$OUT/$name.csr"
  cat "$OUT/$name.pem" "$OUT/ca.pem" > "$OUT/$name.chain.pem"
  printf '   %-22s %s -> %s  (%s)\n' "$name" "$nb" "$na" "${*:-standaard}"
}

# Datums (UTC, formaat YYYYMMDDHHMMSSZ). Start = gisteren 00:00, zodat
# klokverschil geen rol speelt en de looptijd exact in dagen is.
start_epoch=$(( $(date -u -j -f %Y%m%d%H%M%S "$(date -u +%Y%m%d)000000" +%s) - 86400 ))
d() { date -u -r $(( start_epoch + $1 * 86400 )) +%Y%m%d%H%M%SZ; }
S=$(d 0)

echo "== Leaf-certificaten (start $S)"
#       naam                 not_before       not_after
leaf  01_d397              "$S"             "$(d 397)"
leaf  02_d398              "$S"             "$(d 398)"
leaf  03_d399              "$S"             "$(d 399)"
leaf  04_d824              "$S"             "$(d 824)"
leaf  05_d825              "$S"             "$(d 825)"
leaf  06_d826              "$S"             "$(d 826)"
leaf  07_d1095_3jr         "$S"             "$(d 1095)"
leaf  08_d3650_10jr        "$S"             "$(d 3650)"
# Apple: de 825-dagenregel geldt voor certs uitgegeven op/na 1 juli 2019.
leaf  09_legacy_20190630   "20190630000000Z" "20300101000000Z"
leaf  10_legacy_20190701   "20190701000000Z" "20300101000000Z"
# Overige Apple-eisen ter vergelijking (alle 397 dagen)
leaf  11_nosan             "$S"             "$(d 397)" nosan
leaf  12_noeku             "$S"             "$(d 397)" noeku
leaf  13_rsa1024           "$S"             "$(d 397)" rsa1024
leaf  14_sha1              "$S"             "$(d 397)" sha1
leaf  15_expired           "20240101000000Z" "20250101000000Z"
leaf  16_notyetvalid       "$(d 30)"        "$(d 397)"

echo "== Klaar. CA: $OUT/ca.pem"
