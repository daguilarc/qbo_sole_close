#!/bin/sh
# deliberately broken copy: turns every "Credit" of a plan answer into "Debit"
/Users/diegoaguilar-canabal/Desktop/qbo-closing-entry/formal/.lake/build/bin/qbo_rule "$@" | if [ "$1" = plan ]; then sed 's/"Credit"/"Debit"/g'; else cat; fi
