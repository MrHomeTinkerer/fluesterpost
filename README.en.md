<p align="center">
  <img alt="Flüsterpost" src="docs/logo.png" width="420">
</p>

# Flüsterpost

[Deutsch](README.md) · **English**

**Self-hosted WhatsApp integration for Home Assistant.**
No GREEN-API, no third-party servers, no Meta Business account.
*Home Assistant whispers, WhatsApp delivers.* (“Flüsterpost” is German for the game “Telephone”.)

> [!WARNING]
> Flüsterpost uses an **unofficial** WhatsApp interface ([Baileys](https://github.com/WhiskeySockets/Baileys)).
> WhatsApp may **ban** numbers connected this way. Preferably use a **secondary number**,
> not your main number. Use at your own risk. This project is not affiliated with WhatsApp or Meta.

Flüsterpost consists of two parts – **you need both**:

| Part | What it does |
|---|---|
| **App “Flüsterpost Bridge”** (formerly “add-on”) | Links to WhatsApp via QR code (like WhatsApp Web) and provides a local REST API. Comes with its own page in the sidebar. |
| **Integration “Flüsterpost”** | Brings WhatsApp into Home Assistant: notifications, actions, events, sensors – all set up through the UI. |

If one of them is missing, the other points it out: the app's page shows “One more step: set up the integration”,
and the integration's setup dialog tells you whether the app is not installed or not running.

**Languages:** If Home Assistant is set to German, everything is in German; for every other language it is in English.

---

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Setup](#setup)
- [Sending messages](#sending-messages)
- [Receiving messages](#receiving-messages)
- [Reactions 👍/👎](#reactions-)
- [Assist via WhatsApp](#assist-via-whatsapp)
- [Monitoring the connection](#monitoring-the-connection)
- [Example automations](#example-automations)
- [Known limitations](#known-limitations)
- [Supported accounts](#supported-accounts)
- [Removal](#removal)
- [Security and privacy](#security-and-privacy)
- [Troubleshooting](#troubleshooting)
- [Bridge REST API](#bridge-rest-api)
- [Development](#development)
- [License](#license)

---

## Features

- 📤 **Send** to numbers and groups – text, images, videos, audio, documents (by URL or local file, e.g. a camera snapshot)
- 🔔 **Notify entities** per recipient (`notify.send_message`), with title; unavailable while WhatsApp is disconnected
- 📥 **Receive**: incoming messages fire the `fluesterpost_message_received` event – **only from allowed senders**
- 👍 **Reactions** in both directions: Home Assistant reacts with an emoji, and you can answer questions with 👍/👎
- 🤖 **Assist via WhatsApp** (optional): write to your home like to the voice assistant, with a keyword, also in groups
- 🩺 **Connection monitoring**: sensor, repair issues and a push notification to your phone, devices selectable on the app page
- 🖥️ **Sidebar page**: QR code, status, API key, test message, group IDs, example automations, Assist settings
- 🔁 **Restarts without a new QR code**, automatic reconnect
- 🐢 **Send throttle**: at most one message per second (reduces the ban risk), queued instead of lost
- 🇩🇪🇬🇧 **German and English**, chosen automatically (German only for German, otherwise English)

## Requirements

- **Home Assistant OS** or **Supervised** (for the app), at least **Home Assistant 2026.12.2**
  (contains the fix for security vulnerabilities in the JSON library `orjson`, see the [changelog](fluesterpost_bridge/CHANGELOG.md))
- Architecture **amd64** or **aarch64** (e.g. Raspberry Pi 4/5, Intel/AMD PCs, VMs)
- A phone with WhatsApp for the number Flüsterpost should use (preferably a secondary number).
  The phone must be online occasionally: WhatsApp unlinks devices when the phone has been offline for
  about **14 days**.

## Installation

### 1. App (formerly “add-on”)

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FMrHomeTinkerer%2Ffluesterpost)

Or manually:

1. **Settings → Apps**, open the store → **⋮ → Repositories**
2. Add `https://github.com/MrHomeTinkerer/fluesterpost`
3. Install **Flüsterpost Bridge** (building takes a few minutes) and **start** it
4. Enable **“Show in sidebar”**

### 2. Integration

**With the Marketplace** (built into Home Assistant, successor of HACS):

1. Open the **Marketplace** in the sidebar → **⋮** → add a custom repository:
   `https://github.com/MrHomeTinkerer/fluesterpost`, category **Integration**
2. Install **Flüsterpost**
3. **Restart** Home Assistant

> [!NOTE]
> Custom repositories require the Marketplace to be connected to GitHub
> (*Settings → Devices & services → Marketplace → Reconfigure*).

**Without the Marketplace:** copy the folder `custom_components/fluesterpost` to `/config/custom_components/` and restart Home Assistant.

## Setup

1. **Link WhatsApp:** open **Flüsterpost** in the sidebar. On your phone in WhatsApp go to
   **Settings → Linked devices → Link a device** and scan the QR code.
   The status changes to **“Connected”**.
2. **Copy the API key:** on the same page under **API key** → “Copy”.
   (It is also shown in the app log.)
3. **Add the integration:** **Settings → Devices & services → Add integration → Flüsterpost**.
   Host and port (`8099`) are prefilled – the integration detects the host from the installed app
   (installed locally: `local-fluesterpost-bridge`, from GitHub: `<id>-fluesterpost-bridge`). Just enter the API key.
   If the app is missing or not running, the dialog says so and links to the installation.
   The integration sets up the webhook for incoming messages by itself.
4. **Add recipients:** in the integration choose **“Add recipient”** → *Phone number* or *Group*
   (groups are picked from a list). Each recipient gets its own entity, e.g. `notify.whatsapp_me`.
5. **Set allowed senders:** in the integration choose **“Configure”** → pick your recipients from the list
   or type numbers (e.g. `15551234567`), group IDs (`…@g.us`) or LIDs (`…@lid`). **Without an entry, no message reaches Home Assistant.**

### App options

| Option | Meaning |
|---|---|
| `api_key` | Leave empty → a random key is generated on first start |
| `webhook_url` | Optional, normally set by the integration itself |
| `log_level` | `trace`, `debug`, `info` (default), `warn`, `error`, `fatal` |

## Sending messages

**Through a recipient (notification):**

```yaml
action: notify.send_message
target:
  entity_id: notify.whatsapp_me
data:
  title: "Washing machine"
  message: "The laundry is done! 🧺"
```

The title appears **in bold** above the message.

**Through the integration's actions:**

| Action | Fields |
|---|---|
| `fluesterpost.send_message` | `to` (number, international), `message` |
| `fluesterpost.send_group_message` | `group_id`, `message` |
| `fluesterpost.send_media` | `to` **or** `group_id`; `url` **or** `file`; optional `caption`, `filename` |
| `fluesterpost.react` | `message_id`, `emoji` (default 👍, empty = remove reaction) |

All `send_*` actions can return the `message_id` (`response_variable`).

```yaml
action: fluesterpost.send_media
data:
  group_id: "120363012345678901@g.us"
  file: /config/www/snapshot.jpg
  caption: "Someone is at the door"
```

Local files must be allowed under [`allowlist_external_dirs`](https://www.home-assistant.io/integrations/homeassistant/#allowlist_external_dirs).
Group IDs are listed on the Flüsterpost page in the sidebar.

## Receiving messages

Every message from an **allowed sender** fires the `fluesterpost_message_received` event:

| Field | Content |
|---|---|
| `sender` | Sender's number (e.g. `15551234567`) |
| `sender_name` | Display name in WhatsApp |
| `sender_lid` | WhatsApp LID (if the number is unknown) |
| `text` | Text or caption |
| `is_group`, `group_id` | Group message yes/no, group ID |
| `timestamp` | Time (ISO 8601) |
| `message_id` | ID of the message (e.g. for `fluesterpost.react`) |
| `message_type` | e.g. `conversation`, `imageMessage` |
| `assist` | `true` if Assist answered the message |

To try it: **Developer tools → Events → listen to `fluesterpost_message_received`**.

## Reactions 👍/👎

- **Home Assistant reacts:** `fluesterpost.react` with the `message_id` of a received or sent message.
- **You react:** every reaction from an allowed sender fires `fluesterpost_reaction_received`
  (`message_id`, `emoji`, `removed`, `target_from_me`, `sender`, `sender_name`, `is_group`, `group_id`, `timestamp`).

This lets you build **questions** – see [`examples/en/question_with_reaction.yaml`](examples/en/question_with_reaction.yaml).
Important: use `fluesterpost.send_message` for this (not `notify`), because only the action returns the `message_id`.

Reactions work for the **last 500 messages** since the app last started.

## Assist via WhatsApp

Optional, switched on and off in the sidebar (default: off). Your **preferred voice assistant**
(Settings → Voice assistants) then answers WhatsApp messages – just like with voice control.

- **Keyword** (preset or custom, e.g. “Home”): only messages like “Home, turn off the lights” go to Assist.
  This way Assist and your own automations don't get in each other's way.
- **Group chats** (optional): only with a keyword, the answer goes to the group.
- **Confirm completed commands with 👍 only** (optional): instead of “Turned off the lights” you get a thumbs-up.
  Questions and errors are still answered with text.
- Follow-up questions from Assist (“Which light?”) continue in the same chat.
- Assist only answers **allowed senders** and only controls what is **exposed** to Assist.

> [!TIP]
> The built-in assistant only answers “How warm is it in the …?” with **thermostats**.
> With [`examples/en/temperature_in_room.yaml`](examples/en/temperature_in_room.yaml) it also uses temperature sensors.

## Monitoring the connection

- **Binary sensor “WhatsApp connected”** (off = disconnected, logged out or app unreachable)
- **Sensor “Status”** (`connected`, `qr`, `connecting`, `disconnected`, `logged_out`, `starting`)
- **Repair issues** under *Settings → Repairs* if WhatsApp is disconnected for more than 5 minutes
  or the app is unreachable – they disappear by themselves
- **Notification to your phone:** on the Flüsterpost page, under “Notification when WhatsApp is disconnected”, pick
  the devices with the Home Assistant app. Also works when the Flüsterpost Bridge app is no longer running.
- **Blueprint “Flüsterpost: WhatsApp disconnected”** as an alternative for custom flows: push notification to your phone (Home Assistant app),
  device picked from a list. The integration creates it automatically under
  *Settings → Automations & scenes → Blueprints* (in German if Home Assistant is set to German, otherwise in English).

The bridge reports status changes immediately; in addition, the integration polls every 60 seconds.
WhatsApp drops the connection for a few seconds several times a day. To keep this out of the history, the sensors only
show a disconnection after 60 seconds (“logged out” and “QR code” immediately).

## Example automations

All templates are in [`examples/en/`](examples/en/) (German: [`examples/de/`](examples/de/)) and are also
available with a copy button on the Flüsterpost page in the sidebar.
To add one: *Create automation → ⋮ → Edit in YAML*.

**Notification when the washing machine is done** ([`washing_machine_done.yaml`](examples/en/washing_machine_done.yaml)):

```yaml
alias: "WhatsApp: Washing machine done"
description: "Sends a WhatsApp message when the washing machine has used almost no power for 3 minutes."
mode: single
triggers:
  - trigger: numeric_state
    entity_id: sensor.washing_machine_power
    below: 5
    for:
      minutes: 3
actions:
  - action: notify.send_message
    target:
      entity_id: notify.whatsapp_me
    data:
      title: "Washing machine"
      message: "The laundry is done! 🧺"
```

**React to “lights off” – only from allowed numbers** ([`lights_off_via_whatsapp.yaml`](examples/en/lights_off_via_whatsapp.yaml)):

```yaml
alias: "WhatsApp: Lights off by message"
description: "Turns the light off when an allowed sender writes “lights off”, and replies."
mode: single
triggers:
  - trigger: event
    event_type: fluesterpost_message_received
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.text | trim | lower == 'lights off' }}"
actions:
  - action: light.turn_off
    target:
      entity_id: light.living_room
  - action: fluesterpost.send_message
    data:
      to: "{{ trigger.event.data.sender }}"
      message: "Done, the lights are off. 💡"
```

> [!IMPORTANT]
> The “allowed numbers only” check is done by the integration: messages from other senders never
> fire the event. Still: only add senders you trust with control of your home.

More templates: [`question_with_reaction.yaml`](examples/en/question_with_reaction.yaml) (question with 👍/👎),
[`temperature_in_room.yaml`](examples/en/temperature_in_room.yaml) (Assist sentences for temperature sensors).

## Known limitations

- **Unofficial interface:** WhatsApp may ban the number; changes on WhatsApp's side can break Flüsterpost
  temporarily until Baileys is updated.
- **One WhatsApp account per Home Assistant** (one bridge, one integration).
- The phone with the number must be **online about every 14 days**, otherwise WhatsApp unlinks the bridge.
- **Receiving:** text and captions. Images, voice messages and files themselves are not stored.
- **Reactions** only for the last 500 messages since the app started.
- **The app** needs Home Assistant OS or Supervised (Home Assistant Container has no apps).
- **Home Assistant with its own SSL certificate** (`ssl_certificate`): the internal webhook URL won't match the certificate.
- The **built-in assistant** only understands fixed sentence patterns (see Assist sentences); free-form sentences need an AI agent.

## Supported accounts

- Regular **WhatsApp accounts** and accounts of the **WhatsApp Business app**, linked as a “linked device”.
- **Not** Meta's WhatsApp Business **API** (Cloud API).

## Removal

1. **Integration:** *Settings → Devices & services → Flüsterpost → ⋮ → Delete*.
   The webhook URL in the bridge is reset automatically.
2. Installed via the Marketplace: there **Flüsterpost → Uninstall**; otherwise delete the folder
   `custom_components/fluesterpost`. Then restart Home Assistant.
3. **App:** *Settings → Apps → Flüsterpost Bridge → Uninstall* (also deletes the stored WhatsApp session).
4. **On the phone:** WhatsApp → *Settings → Linked devices* → **log out** the device (Chrome/Ubuntu).
5. Optional: delete your own automations and the blueprint under *Settings → Automations & scenes → Blueprints*.

## Security and privacy

- Everything runs **locally** in your Home Assistant. Messages go directly between the bridge and WhatsApp.
- The bridge REST API requires an **API key** (`X-Api-Key`) and is only reachable inside the
  Home Assistant network (port 8099 is closed to the outside by default).
- The sidebar page is only reachable through Home Assistant (ingress) and only for administrators.
  It is shown in the language of your Home Assistant profile (German, otherwise English).
- The webhook for incoming messages is restricted to the local network (`local_only`).
- Incoming messages only reach Home Assistant **from allowed senders**.
- The WhatsApp session is stored in the app under `/data` and is included in backups of the app.
  Anyone with such a backup can take over the session – protect your backups accordingly.

## Troubleshooting

| Problem | Solution |
|---|---|
| No QR code appears | Check the app log; reload the sidebar page |
| “WhatsApp is not connected” | Check the status on the Flüsterpost page, scan the QR code again if needed |
| Repair issue “Link WhatsApp again” | The phone with this number was offline too long or the device was removed in WhatsApp → scan the QR code again |
| Incoming messages don't arrive | Is the sender listed under “Configure → Allowed senders”? The webhook URL is shown there as well |
| “The number is not registered on WhatsApp” | Use the international format without a leading 0 (`15551234567`) |
| Reaction: “message not (or no longer) known” | Only the last 500 messages since the app started are known |
| Home Assistant uses SSL directly (`ssl_certificate`) | The webhook URL `https://homeassistant:…` won't match the certificate – known limitation |

More details: app option `log_level: debug`. For bug reports: *Settings → Devices & services → Flüsterpost → ⋮ →
Download diagnostics* – keys, numbers and names are redacted.

## Bridge REST API

For your own tools; every request needs the `X-Api-Key` header. Error messages are returned in German
if the request asks for German (`X-Language: de` or `Accept-Language: de…`), otherwise in English.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/status` | Connection status, own number, queue |
| `GET` | `/qr` | QR code as PNG (key also as `?api_key=`) |
| `POST` | `/send` | `{ "to": "15551234567", "message": "…" }` |
| `POST` | `/send/group` | `{ "group_id": "…@g.us", "message": "…" }` |
| `POST` | `/send/media` | `to` or `group_id`; `url` or `base64` (+ `mimetype`); optional `caption`, `filename` |
| `POST` | `/react` | `{ "message_id": "…", "emoji": "👍" }` |
| `GET` | `/groups` | Groups with ID, name, member count |
| `GET`/`PUT` | `/webhook` | Read/set the webhook URL |

Errors always come as `{ "success": false, "error": "…", "code": "…" }`.

## Development

```text
fluesterpost/
├── repository.yaml                 # app repository
├── fluesterpost_bridge/            # app (Node.js, Baileys)
│   ├── src/                        # bridge, REST API, sidebar page
│   └── test/                       # node:test
├── custom_components/fluesterpost/ # integration (Python)
├── tests/integration/              # pytest-homeassistant-custom-component
├── examples/de, examples/en        # example automations (tested)
└── tools/sync_examples.py          # copies the examples into the sidebar page
```

- **Bridge:** `cd fluesterpost_bridge && npm ci && npm test && npm run lint`
- **Integration:** `ruff check . && ruff format --check .`, `mypy custom_components/fluesterpost` (strict, see `mypy.ini`) and the tests with
  `pytest-homeassistant-custom-component`. Home Assistant 2026.12 replaces `httpx` with `httpx2`,
  so load Home Assistant before pytest: `python -c "import homeassistant, sys, pytest; sys.exit(pytest.main())"`

## License

[MIT](LICENSE). Flüsterpost uses [Baileys](https://github.com/WhiskeySockets/Baileys) (MIT).
WhatsApp is a trademark of Meta Platforms, Inc.; this project is independent of it.
