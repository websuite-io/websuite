#!/bin/bash
#
# Laeuft jede Nacht fuer jedes Add-on (maintenance/update_everything.sh), auch fuer nicht
# installierte und ohne den Ordner des Add-ons als Arbeitsverzeichnis. WebSuite kommt als neues
# Paket (Add-on hochladen); die Nacht hat hier nichts zu tun.
[ -d /root/websuite ] || exit 0
exit 0
