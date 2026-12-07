#!/bin/sh
# deliberately broken copy: the retained-earnings display text of every plan answer is wrong
/Users/diegoaguilar-canabal/Desktop/qbo-closing-entry/formal/.lake/build/bin/qbo_rule "$@" | if [ "$1" = plan ]; then sed -E 's/("retained":\{"cents":-?[0-9]+,"text":")[^"]*/\19.99/'; else cat; fi
