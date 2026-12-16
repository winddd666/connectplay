# Exact radius-one horizon and a self-renewing conditional panel

- [White survives ten](radius-one-ten/README.md): White can prevent every Black seven through Black move 10 when White is limited to adjacent replies or passes. Together with the [independent eleven-move Black attack](https://github.com/winddd666/connectplay/blob/5b9b382ad7e6ea779907da847727a9a2c6aabae7/certificates/g7-planning-gates-v1/radius-one-eleven/README.md) this makes the fastest guaranteed Black win exactly move 11 in that restricted game. It applies even if White may win by a seven, and does not settle unrestricted play.
- [Two-sided conditional renewal](diagonal-panel/README.md): adjacent physically completed rails protect every real seven in the associated rectangular interior. Each rail can start with a legal local trigger and renew at both ends without further donations. Any deviation can be met keeping the old 232 globally and all already completed panels. This does not force the helping moves, or empty-board 240/240. The [immutable selector checker](https://github.com/winddd666/connectplay/blob/29f734253234865f69bf2646cb9f26efa9864b85/certificates/g7-adaptive-choice-v1/diagonal-selector/check.py) is bundled for offline use.

```sh
python3 -B certificates/g7-exact-eleven-and-panel-v1/verify_all.py
```
