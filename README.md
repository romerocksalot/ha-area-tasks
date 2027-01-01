# HA Area Tasks

Household tasks per Home Assistant area, for everyone in the house. One overview in the sidebar shows what needs doing, where, and who is working on it.

[![Open HA Area Tasks in the Marketplace of your Home Assistant.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=romerocksalot&repository=ha-area-tasks&category=integration)

![Board with the columns Idea, Ready to do and In progress](https://raw.githubusercontent.com/romerocksalot/ha-area-tasks/main/docs/overview.jpg)

## Features

- **Uses what you already have.** Areas, icons, people and devices come straight from Home Assistant.
- **A board on your tablet and computer.** Drag a task to the next column, or switch to all areas side by side. See [Board and areas](#board-and-areas).
- **Your house at a glance.** The light is on in every area with something to do, on your tablet and on your phone. See [Your house](#your-house).
- **Made to share.** Every task shows who created it and when, and who is working on it right now. Changes appear immediately on every open screen.
- **Deadlines.** The number of overdue tasks shows in the sidebar.
- **Repeating tasks.** Let a task come back every few weeks, months or years. See [Repeating tasks](#repeating-tasks).
- **Notifications, if you want them.** Choose per person and per device. See [Notifications](#notifications).
- **Deadlines in your calendar**, next to your other calendars in Home Assistant. See [Calendar](#calendar).
- **On your dashboard.** A sensor per area shows how many tasks are open, and a tap opens them. See [On your dashboard](#on-your-dashboard).
- **Shopping list** with the materials for all tasks.
- **Works with AI, if you want.** Ask an AI app such as Claude about your tasks. See [Ask an AI about your tasks](#ask-an-ai-about-your-tasks).
- **Details per task:** priority, status, one or more people, photos and note.
- **Details per area:** paint colour, dimensions, floor covering and light bulbs.
- **Device alerts for admins.** Turn a low battery, an unreachable device, or a humidity, CO2 or temperature reading into a task. You set the limits.
- **Your look.** Choose the glass style with your own background, or the Home Assistant style that follows your theme, light or dark.
- **Your language.** The app follows the language of each user's Home Assistant profile. See [Languages](#languages).

HA Area Tasks reads your devices but never switches anything.

### Board and areas

On a tablet or computer, the board shows the tasks by status. Drag a task to another column to change its status; on a touchscreen, hold it for a moment first. Dragging a task to **In progress** is the same as selecting **Start**. The column **Needs materials** shows up when a task needs something.

Select **Areas** at the top to see the tasks per area instead. Or select **House** to see [your house](#your-house). The app remembers what each user chose.

![Tasks per area, side by side](https://raw.githubusercontent.com/romerocksalot/ha-area-tasks/main/docs/areas.jpg)

### Your house

![Your house with the light on in every area that has tasks](https://raw.githubusercontent.com/romerocksalot/ha-area-tasks/main/docs/house.jpg)

**House** draws your home from your areas. The light is on where there is something to do: yellow for open tasks, green for a task in progress and red for an overdue task. Select an area to see its tasks. Below the house you find the task that comes first for you. It is day or night outside, just like at your home.

The floors come from Home Assistant, under **Settings > Areas, labels & zones**. Give each floor a level, so the app knows the order. Without floors the app makes a guess from the names, such as the attic under the roof and the basement below the ground. Gardens and other outdoor areas are next to the house.

### Everything about one area

![Area with its tasks](https://raw.githubusercontent.com/romerocksalot/ha-area-tasks/main/docs/area.jpg)

Select the name of an area in the list to open it. Tap the **i** next to the name for the paint colour, dimensions, floor covering and light bulbs.

### On your phone

The two buttons at the top switch between the list of areas and your house. The app remembers this choice separately from the one on your tablet or computer.

<img src="https://raw.githubusercontent.com/romerocksalot/ha-area-tasks/main/docs/phone.jpg" alt="List of areas, house and task form on a phone" width="800">

## Installation

Requires Home Assistant 2026.12 or newer.

### Marketplace

1. Go to **Settings > Marketplace**, search for **HA Area Tasks** and open it. Or select the button at the top of this page.
2. Install **HA Area Tasks** and restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration** and choose **HA Area Tasks**.

Can't find it in the Marketplace? Select **Add from link** there and add `https://github.com/romerocksalot/ha-area-tasks`.

### Manual

Copy `custom_components/ha_area_tasks` to the `custom_components` folder in your configuration folder, restart Home Assistant and follow step 3 above.

## Settings

Only admins of Home Assistant see the gear icon that opens the settings. The number next to it shows how many devices need attention, such as a low battery. Those devices are at the top, and you can turn each one into a task or mute its alerts.

![Settings with devices that need attention](https://raw.githubusercontent.com/romerocksalot/ha-area-tasks/main/docs/settings.jpg)

| Setting | What you choose |
| --- | --- |
| **Appearance** | The glass style with your own background, or the Home Assistant style. Applies to everyone; with the Home Assistant style, each user keeps their own theme. |
| **Name and Icon** | The name of the app in each language, and its icon. The default is the paint bucket; you can choose any other Home Assistant icon. Both show in the sidebar and at the top of the app. |
| **Device Alerts** | When a device needs attention: battery, unavailable, CO2, temperature and humidity. |
| **People** | Per person: who can use the app, who can get tasks, and which devices get [notifications](#notifications). |
| **Calendar** | Deadlines in the [calendar](#calendar) of Home Assistant. Off by default. |
| **Sensors per Area** | A sensor for every area, for [your dashboard](#on-your-dashboard). Off by default. |
| **AI Access** | Whether [an AI](#ask-an-ai-about-your-tasks) can read your tasks, or also create and update them. Off by default. |

### Everything per person

<img src="https://raw.githubusercontent.com/romerocksalot/ha-area-tasks/main/docs/people.jpg" alt="The settings of each person, and a task that only admins can see" width="600">

Under **People**, everything about a person is in one place. Whether someone is an admin or a user comes from Home Assistant.

### Tasks that only admins see

An admin can turn on **Only for admins** in a task to hide it from other users, for example for maintenance of Home Assistant or a surprise. Such a task has an **Only admins** label, and only admins can be assigned to it. It is left out of the sensors, the calendar and the notifications of other users. Admins can filter on these tasks.

## Repeating tasks

Tap the arrows next to the deadline of a task and choose how often it comes back, such as every 3 months. Then choose what the next deadline counts from:

- **When done:** counts from the day you complete it. Good for cleaning a filter.
- **Fixed date:** keeps to the calendar, also when you are late. Good for a yearly inspection.

When you complete the task, the next one is planned for you. It stays out of sight until two weeks before its deadline, or two days for a task that repeats every one to three weeks. Until then you find it under **Planned**.

## On your dashboard

There are always three sensors: the number of open tasks, tasks in progress and overdue tasks. You can also use them in an automation.

For a sensor per area, open **Sensors per Area** in the settings of HA Area Tasks and turn it on. Every area then gets its own sensor with the number of open tasks, such as `sensor.ha_area_tasks_kitchen`. New areas are added by themselves.

The sensors per area never show titles. Everyone in the house can see them, also people without access to the app. Tasks that only admins see are not counted. If you turn the setting off, the sensors are removed. To leave out a single area, disable its sensor in Home Assistant.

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

In the settings of HA Area Tasks, open **People** and choose per person the phones and tablets that get them. You see every device that has the Home Assistant app with notifications allowed. All of them are off by default. A device you turn on gets a notification right away, so you know that it works.

A notification comes:

- when someone else gives you a task;
- at 9:00, in one message, for tasks that are due today, that became overdue, or that come up again because they repeat. On a day without news you get nothing.

Tasks without a person go to everyone. A tap opens the app. Someone without access to the app gets no notifications.

## Calendar

In the settings of HA Area Tasks, open **Calendar** and turn it on. Home Assistant then gets a calendar with the deadlines of all open tasks. It is only for looking: you change a deadline in the app.

Everyone in the house can see the titles and areas in this calendar, also people without access to the app. Tasks that only admins see are left out.

## Ask an AI about your tasks

An AI app such as Claude can read your tasks and think along: what can I do this weekend, what do I need to buy, how do I approach this repair? This uses the [Model Context Protocol](https://www.home-assistant.io/integrations/mcp_server/) integration of Home Assistant.

1. Add the **Model Context Protocol** integration in Home Assistant and connect your AI app to it.
2. In the settings of HA Area Tasks, open **AI Access** and turn it on.

A second switch lets the AI create and update tasks. It can then also write an **approach**: the steps to do a task, which you read in the task. Only the AI can write there. It can never delete a task, and only add to your notes and materials.

<img src="https://raw.githubusercontent.com/romerocksalot/ha-area-tasks/main/docs/ai.jpg" alt="AI access with two switches, and a task with an approach written by AI" width="600">

An admin can also ask which devices need attention, for example "which batteries do I have to replace?", and have the AI create a task for them. You do not have to expose those devices to Assist.

The AI sees everything in your tasks except the photos, and the details of each area. When it is logged in as an admin, it also sees the tasks that are only for admins. What it reads is sent to the maker of that AI.

**Why no photos?** Home Assistant can only pass text to an AI for now ([known issue](https://github.com/home-assistant/core/issues/191949)). The AI does see how many photos a task has. Until Home Assistant supports images, add a photo to the chat yourself when it would help.

## Languages

Danish, Dutch, English, French, German, Italian, Polish, Portuguese, Spanish and Swedish. Everyone sees the app in the language of their own Home Assistant profile. With any other language, the app is in English.

Most translations were made by AI. Corrections and new languages are welcome: copy a file in `custom_components/ha_area_tasks/frontend/languages` and one in `translations`, and add the language to `TITLES` in `const.py`.

## Good to know

- **Access:** everyone who can log in to Home Assistant can see and change the tasks, unless an admin turns this off for someone under **People**. The app then disappears from their sidebar.
- **What everyone can see:** Home Assistant does not limit who sees a sensor or a calendar. The sensor for overdue tasks contains the titles of those tasks, and the number of overdue tasks that only admins see. Their titles are only sent to admins.
- **Data:** tasks are stored in `.storage/ha_area_tasks` and photos in `ha_area_tasks/photos`, both in your configuration folder and therefore part of a Home Assistant backup. They stay there when you [remove the app](#removing-the-app).

## Removing the app

1. Go to **Settings > Devices & services > HA Area Tasks**, open the menu with the three dots and choose **Delete**. The app and its sensors disappear right away.
2. Uninstall HA Area Tasks in the Marketplace, or delete the folder `custom_components/ha_area_tasks` if you installed it manually.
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

## Powered by coffee

HA Area Tasks is free. But years of careful research show that more coffee leads to more new features. [Buy me a coffee on Ko-fi](https://ko-fi.com/romerocksalot).

## License

HA Area Tasks is open source under the [GNU Affero General Public License v3.0](LICENSE). You can use, change and share it. When you share a changed version, or let others use it over a network, you must make your changed code available under the same license.

Versions up to 0.13.0 were released under the MIT License, and versions 0.13.1 to 0.14.1 under the PolyForm Noncommercial License 1.0.0.

The icons come from [Material Design Icons](https://github.com/Templarian/MaterialDesign) (Apache License 2.0).
