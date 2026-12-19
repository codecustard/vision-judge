# vj-note/0

A note says what one game screenshot should show. `vj check` compares the shot with its note.

A note is a JSON object with three fields:

- **setting**: where the shot is. One of:
  - `outdoor`
  - `indoor`
  - `underground`: a cave, mine, cellar or dungeon
  - `water`: on or at water (open water, a pond or pool in view, standing in water)
- **light**: `lit`, or `dark` (night, or lights out).
- **visitors**: players from other games who should be in the shot. Can be empty. Each visitor has:
  - **name**: the name on its name tag.
  - **from** (optional): the game it came from, as shown on its tag (`name · game`).
  - **x**, **y**: where its feet should be, as fractions of the picture's width and height. `0, 0` is the top left; `1, 1` is the bottom right. So `x: 0.5, y: 0.8` means the middle, near the bottom.

You can add `"format": "vj-note/0"` to mark the version. Other fields are rejected, so typos show up as errors instead of being ignored.

## What vj checks

- **visitors**:
  - `ok`: every listed visitor is shown within about 15% of the picture from its spot.
  - `missing`: at least one isn't shown.
  - `misplaced`: all are shown, but at least one is far from its spot.
- **place**:
  - `ok`: the shot looks like the setting and light in the note.
  - `wrong`: it doesn't.

A shot passes when both are `ok`.

The figure tagged `(you)` is the camera player, not a visitor; don't list it. Figures without a visitor's name tag are the game's own characters; vj ignores them.

## Examples

A visitor standing on the right, outdoors in daylight:

```json
{
  "format": "vj-note/0",
  "setting": "outdoor",
  "light": "lit",
  "visitors": [
    {"name": "lark", "from": "tiny-mmo", "x": 0.83, "y": 0.79}
  ]
}
```

Two visitors in a dark cave:

```json
{
  "format": "vj-note/0",
  "setting": "underground",
  "light": "dark",
  "visitors": [
    {"name": "bix", "from": "3D template", "x": 0.42, "y": 0.71},
    {"name": "moss", "from": "Pixel Hop", "x": 0.18, "y": 0.66}
  ]
}
```

## Where notes go

- One note for one shot: `vj check shot.png --note scene.json`.
- A folder of shots: put `name.json` next to each `name.png`, then run `vj check folder/`. `--note` instead uses one note for every shot.

## JSON Schema

Also in [`vj-note.schema.json`](vj-note.schema.json).

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://raw.githubusercontent.com/codecustard/vision-judge/main/docs/vj-note.schema.json",
  "title": "vj-note/0",
  "type": "object",
  "required": [
    "setting",
    "light",
    "visitors"
  ],
  "additionalProperties": false,
  "properties": {
    "format": {
      "const": "vj-note/0"
    },
    "setting": {
      "enum": [
        "outdoor",
        "indoor",
        "underground",
        "water"
      ]
    },
    "light": {
      "enum": [
        "lit",
        "dark"
      ]
    },
    "visitors": {
      "type": "array",
      "items": {
        "type": "object",
        "required": [
          "name",
          "x",
          "y"
        ],
        "additionalProperties": false,
        "properties": {
          "name": {
            "type": "string",
            "minLength": 1
          },
          "from": {
            "type": "string",
            "minLength": 1
          },
          "x": {
            "type": "number",
            "minimum": 0,
            "maximum": 1
          },
          "y": {
            "type": "number",
            "minimum": 0,
            "maximum": 1
          }
        }
      }
    }
  }
}
```

## Version

`vj-note/0` is the first version. A change that breaks old notes gets a new number.
