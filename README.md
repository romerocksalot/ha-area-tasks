# HA Area Tasks

Household tasks per Home Assistant area, for everyone in the house. One overview in the sidebar shows what needs doing, where, and who is working on it.

[![Open your Home Assistant instance and open this repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=romerocksalot&repository=ha-area-tasks&category=integration)

![Overview with all tasks per area and filters at the top](https://raw.githubusercontent.com/romerocksalot/ha-area-tasks/main/docs/overview.jpg)

## Features

- **Uses what you already have.** Areas, icons, people and devices come straight from Home Assistant.
- **Made to share.** Every task shows who created it and when, and who is working on it right now. Changes appear immediately on every open screen.
- **Deadlines.** The number of overdue tasks shows in the sidebar.
- **Repeating tasks.** Tap the arrows next to the deadline to let a task come back every few weeks, months or years. When you complete it, the next one is planned and stays out of sight until shortly before its deadline.
- **Notifications, if you want them.** Choose per person and per device who hears about new tasks and deadlines. See [Notifications](#notifications).
- **Deadlines in your calendar.** Turn on **Calendar** in the settings to see them in the calendar of Home Assistant, next to your other calendars.
- **Shopping list** with the materials for all tasks.
- **Details per task:** priority, status, one or more people, photos and note.
- **Details per area:** paint colour, dimensions, floor covering and light bulbs.
- **Device alerts for admins.** Turn a low battery, an unreachable device, or a humidity, CO2 or temperature reading into a task. You set the limits.
- **Your look.** Choose the glass style with your own background, or the Home Assistant style that follows your theme, light or dark.
- **Your language.** The app follows the language of each user's Home Assistant profile. See [Languages](#languages).

HA Area Tasks reads your devices but never switches anything.

### Everything about one area

![Area with its tasks, paint colour and dimensions](https://raw.githubusercontent.com/romerocksalot/ha-area-tasks/main/docs/area.jpg)

The details stay out of the way until you tap the **i** next to the name of the area.

### On your phone

<img src="https://raw.githubusercontent.com/romerocksalot/ha-area-tasks/main/docs/phone.jpg" alt="Overview and task form on a phone" width="600">

### For admins only

An admin can turn on **Only for Admins** in a task to hide it from other users, for example for maintenance of Home Assistant or a surprise. Such a task has an **Only Admins** label, admins can filter on it, and only admins can be assigned to it.

The gear icon opens the settings and shows how many devices need attention now, such as a low battery. Those devices are at the top. Below them you choose the appearance, the name in each language and the icon, the alert limits, who can use the app and who can be assigned a task.

![Settings with devices that need attention](https://raw.githubusercontent.com/romerocksalot/ha-area-tasks/main/docs/settings.jpg)

## Installation

Requires Home Assistant 2026.12 or newer.

### HACS

1. Select the button at the top of this page. Or add `https://github.com/romerocksalot/ha-area-tasks` in HACS as a custom repository of the type integration.
2. Download **HA Area Tasks** and restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration** and choose **HA Area Tasks**.

### Manual

Copy `custom_components/ha_area_tasks` to the `custom_components` folder in your configuration folder, restart Home Assistant and follow step 3 above.

## Sensors

The integration adds sensors for the number of open tasks, tasks in progress and overdue tasks. You can use them on a dashboard or in an automation. Tasks for admins are not counted.

## On your dashboard

In the settings of HA Area Tasks, open **Sensors per Area** and turn it on. Every area then gets its own sensor with the number of open tasks, such as `sensor.ha_area_tasks_kitchen`. New areas are added by themselves. It is off by default and only admins can change it.

The sensors never show titles, and tasks for admins are not counted. Everyone in the house can see them, also people without access to the app. If you turn the setting off, the sensors are removed. To leave out a single area, disable its sensor in Home Assistant.

These links open the app where you want it. Use the ID or the name of the area. When you close the area or the new task, you are back on your dashboard. You also find both links as `path` and `new_task_path` in the attributes of each sensor.

| Link | Opens |
| --- | --- |
| `/area-tasks?area=kitchen` | the tasks of the kitchen |
| `/area-tasks?area=kitchen&new=1` | a new task for the kitchen |

A standard tile card:

```yaml
type: tile
entity: sensor.ha_area_tasks_kitchen
name: Kitchen
tap_action:
  action: navigate
  navigation_path: /area-tasks?area=kitchen
```

[Bubble Card](https://github.com/Clooos/Bubble-Card), with a button that only shows when there are tasks and a button for a new task:

```yaml
type: custom:bubble-card
card_type: button
button_type: name
name: Kitchen
icon: mdi:silverware-fork-knife
sub_button:
  - entity: sensor.ha_area_tasks_kitchen
    icon: mdi:format-paint
    state_content: state
    visibility:
      - condition: numeric_state
        entity: sensor.ha_area_tasks_kitchen
        above: 0
    tap_action:
      action: navigate
      navigation_path: /area-tasks?area=kitchen
  - icon: mdi:plus
    tap_action:
      action: navigate
      navigation_path: /area-tasks?area=kitchen&new=1
```

## Notifications

In the settings of HA Area Tasks, open **People** and choose per person the phones and tablets that get them. You see every device that has the Home Assistant app with notifications allowed. All of them are off by default and only admins can change it. A device you turn on gets a notification right away, so you know that it works.

A notification comes:

- when someone else gives you a task;
- at 9:00, in one message, for tasks that are due today, that became overdue, or that come up again because they repeat. On a day without news you get nothing.

Tasks without a person go to everyone. Tasks for admins only go to admins. A tap opens the app.

The calendar shows titles and areas to everyone in the house, also to people without access to the app. Tasks for admins are left out.

## Ask an AI about your tasks

An AI app such as Claude can read your tasks and think along: what can I do this weekend, what do I need to buy, how do I approach this repair? This uses the [Model Context Protocol](https://www.home-assistant.io/integrations/mcp_server/) integration of Home Assistant.

1. Add the **Model Context Protocol** integration in Home Assistant and connect your AI app to it.
2. In the settings of HA Area Tasks, open **AI Access** and turn it on. It is off by default and only admins can change it.

A second switch lets the AI create and update tasks. It can then also write an **approach**: the steps to do a task, which you read in the task. Only the AI can write there. It can never delete a task, and only add to your notes and materials.

<img src="https://raw.githubusercontent.com/romerocksalot/ha-area-tasks/main/docs/ai.jpg" alt="AI access with two switches, and a task with an approach written by AI" width="600">

An admin can also ask which devices need attention, for example "which batteries do I have to replace?", and have the AI create a task for them. You do not have to expose those devices to Assist.

The AI sees tasks, notes, materials, names and the details of each area, but not the photos. What it reads is sent to the maker of that AI.

**Why no photos?** Home Assistant can only pass text to an AI for now ([known issue](https://github.com/home-assistant/core/issues/191949)). The AI does see how many photos a task has. Until Home Assistant supports images, add a photo to the chat yourself when it would help.

## Languages

Danish, Dutch, English, French, German, Italian, Polish, Portuguese, Spanish and Swedish. Everyone sees the app in the language of their own Home Assistant profile. With any other language, the app is in English.

Most translations were made by AI. Corrections and new languages are welcome: copy a file in `custom_components/ha_area_tasks/frontend/languages` and one in `translations`, and add the language to `TITLES` in `const.py`.

## Good to know

- **Access:** every user who can log in to Home Assistant can see and change the household tasks, unless an admin turns this off for a user under **People**. The app then disappears from their sidebar and they no longer get any tasks or photos. The last admin always keeps access. The sensors stay visible to everyone; the one for overdue tasks contains the titles of those tasks. Tasks for admins are only sent to admins, and only admins can change them. The number of overdue ones is an attribute of the sensor for overdue tasks, which everyone can see.
- **Data:** tasks are stored in `.storage/ha_area_tasks` and photos in `ha_area_tasks/photos`, both in your configuration folder and therefore part of a Home Assistant backup. They stay there when you [remove the app](#removing-the-app).

## Removing the app

1. Go to **Settings > Devices & services > HA Area Tasks**, open the menu with the three dots and choose **Delete**. The app and its sensors disappear right away.
2. Remove HA Area Tasks in HACS, or delete the folder `custom_components/ha_area_tasks` if you installed it manually.
3. Restart Home Assistant.

Your tasks, photos and settings are kept on purpose: when you install the app again, everything is back. Dashboards and automations that use the sensors are not changed; remove the sensors there yourself.

**To erase your data as well**, first follow the steps above. Then delete these two in your configuration folder:

- the file `.storage/ha_area_tasks`
- the folder `ha_area_tasks`

> [!WARNING]
> This erases all tasks and photos for everyone, and you cannot undo it. Only a backup can bring them back. Do not touch other files in `.storage`: Home Assistant needs them.

Backups you made earlier still contain your tasks. Home Assistant also keeps the style and colors that each user chose; these are harmless and contain no tasks.

## Questions and problems

Please [open an issue](https://github.com/romerocksalot/ha-area-tasks/issues) and mention your version of Home Assistant and of HA Area Tasks. Admins can also do this from the app: open the settings and tap the **i**; both versions are then filled in for you.

## License

You can use, change and share HA Area Tasks for free, as long as it is not for commercial purposes: see the [PolyForm Noncommercial License 1.0.0](LICENSE). Selling it, or using it in something you earn money with, is not allowed. Versions up to 0.13.0 were released under the MIT License.

The icons come from [Material Design Icons](https://github.com/Templarian/MaterialDesign) (Apache License 2.0).
