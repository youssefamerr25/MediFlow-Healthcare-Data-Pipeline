#!/usr/bin/env bash
# Generate Synthea data with CSV export. Settings come from environment variables (see synthea/README.md).
set -euo pipefail

SEED="${SYNTHEA_SEED:-42}"
CLINICIAN_SEED="${SYNTHEA_CLINICIAN_SEED:-42}"
POPULATION="${SYNTHEA_POPULATION:-100}"
REFERENCE_DATE="${SYNTHEA_REFERENCE_DATE:-20261001}"   # YYYYMMDD; fixed so that results are reproducible
STATE="${SYNTHEA_STATE:-Massachusetts}"

echo "[synthea] seed=${SEED} clinician_seed=${CLINICIAN_SEED} population=${POPULATION} ref=${REFERENCE_DATE} state=${STATE}"
rm -rf /tmp/synthea_out
java -jar /opt/synthea/synthea-with-dependencies.jar \
  -s "${SEED}" -cs "${CLINICIAN_SEED}" -p "${POPULATION}" -r "${REFERENCE_DATE}" \
  --exporter.csv.export=true \
  --exporter.fhir.export=false \
  --exporter.hospital.fhir.export=false \
  --exporter.practitioner.fhir.export=false \
  --exporter.baseDirectory=/tmp/synthea_out \
  "${STATE}"

mkdir -p /output/csv /output/metadata
cp /tmp/synthea_out/csv/*.csv /output/csv/
cp /tmp/synthea_out/metadata/*.json /output/metadata/ 2>/dev/null || true
echo "[synthea] done: $(ls /output/csv | wc -l) CSV files written to ./data/raw/csv"
