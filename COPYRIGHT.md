# Urheberrecht und Lizenz

**modulstack.app** — Copyright (C) 2026 Dustin Ludwig

SPDX-License-Identifier: `AGPL-3.0-or-later`

modulstack.app ist der Core; die offene Zusammenstellung heisst **Modulstack Workspace**.
**WebSuite** ist eine Marke und nicht Teil dieser Lizenz (siehe
[`licenses/ADDITIONAL-TERMS.md`](licenses/ADDITIONAL-TERMS.md) und die Markenrichtlinie
[`licenses/TRADEMARKS.md`](licenses/TRADEMARKS.md)). Wie Partner die Marke nutzen können,
beschreibt der Entwurf [`licenses/COMMERCIAL-LICENSING.md`](licenses/COMMERCIAL-LICENSING.md).

## Lizenz

Dieses Programm ist freie Software: Sie dürfen es unter den Bedingungen der GNU Affero
General Public License, Version 3 oder (nach Ihrer Wahl) jeder späteren Version,
weitergeben und verändern. Wer es verändert und anderen über ein Netzwerk zur Nutzung
bereitstellt, muss ihnen den Quellcode der veränderten Fassung anbieten (AGPL Abschnitt 13).
Es gibt keine Gewährleistung. Massgeblich ist der englische Wortlaut:

```
This program is free software: you can redistribute it and/or modify
it under the terms of the GNU Affero General Public License as published
by the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU Affero General Public License for more details.

You should have received a copy of the GNU Affero General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
```

Der vollständige Lizenztext steht in [`LICENSE`](LICENSE). Zusätzliche Bedingungen nach
Abschnitt 7 der AGPL stehen in [`licenses/ADDITIONAL-TERMS.md`](licenses/ADDITIONAL-TERMS.md).

## Fremder Code in diesem Repository

Die Komponenten unter `core/frontend/design/ui/` stammen aus **shadcn-svelte** und wurden
angepasst. Sie stehen unter der MIT-Lizenz:

```
MIT License

Copyright (c) 2023 Hunter Johnston <https://github.com/huntabyte>
Copyright (c) 2023 CokaKoala <https://github.com/adriangonz97>
Copyright (c) 2023 shadcn

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

Abhängigkeiten aus npm und PyPI liegen nicht in diesem Repository; sie werden beim
Einrichten geladen und tragen ihre eigenen Lizenzen.
