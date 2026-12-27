#!/bin/sh
# Builds the tests and runs them all side by side. Usage: Tests/run.sh [seed]
cd "$(dirname "$0")/.." && dotnet build Tests -v q -nologo | grep -E "error|Error" | sed 's/\[.*//' | sort -u
T="$(cygpath -m "$TEMP")/se2-animals-tests"
for t in $(dotnet "$T/bin/Tests.dll" Content/Animals); do (timeout 90 dotnet "$T/bin/Tests.dll" Content/Animals $t ${1:-1} > "$T/$t.txt" 2>&1 || echo "exit $?" >> "$T/$t.txt") & done; wait
cat "$T"/*.txt
