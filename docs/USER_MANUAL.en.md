# Work Log · User manual
[中文](USER_MANUAL.md) · [Srpski](USER_MANUAL.sr.md) · [English](USER_MANUAL.en.md)

> For people who use the system in the workshop: members, team leaders, deputy leaders and administrators.
> For installation, updates, backup and recovery, see the deployment guide: [中文](../deploy/windows/README.md) · [Srpski](../deploy/windows/README.sr.md) · [English](../deploy/windows/README.en.md).
> For developers (and AI), see [AI_GUIDE.md](AI_GUIDE.md).

---

## Contents

1. [What the system does](#1-what-the-system-does)
2. [Open the system and install it on your phone](#2-open-the-system-and-install-it-on-your-phone)
3. [Sign in](#3-sign-in)
4. [Pages at a glance](#4-pages-at-a-glance)
5. [Members: everyday use](#5-members-everyday-use)
6. [Team leaders and deputy leaders: assign and hand over work](#6-team-leaders-and-deputy-leaders-assign-and-hand-over-work)
7. [Projects and scheduled inspections](#7-projects-and-scheduled-inspections)
8. [Attendance, shift changes and overtime](#8-attendance-shift-changes-and-overtime)
9. [Schedule](#9-schedule)
10. [Equipment](#10-equipment)
11. [Administrators](#11-administrators)
12. [Multiple workshops (plant-wide use)](#12-multiple-workshops-plant-wide-use)
13. [When there is no network](#13-when-there-is-no-network)
14. [Frequently asked questions](#14-frequently-asked-questions)

---

## 1. What the system does

- **Record work from each shift.** Enter each job as a task. Write what was done, who did it, when it started and finished, and take photos as evidence.
- **Hand over work.** Use "Hand over" to pass unfinished tasks to the next shift in one step. The next shift can see what it received as soon as it opens "Home".
- **Use three languages.** Write in Chinese, Serbian or English. The system translates into the other two and displays all three.
- **See who is on shift.** The schedule tells the system which team is working, which team is next and who is busy.
- **Manage projects and scheduled inspections.** Split large jobs into sub-tasks and assign them to different teams. Regular inspections are dispatched automatically when due.
- **Use your phone, even offline.** You can enter, start and finish tasks where Wi-Fi is weak. The system uploads them automatically when you reconnect.
- **Keep a record of every change.** Administrators can see who changed what and when. The records cannot be edited or deleted.

## 2. Open the system and install it on your phone

- On a workshop computer or phone, open the address your administrator gave you in a browser (for example, `https://192.168.1.10`).
- **On Android, install the app** (from version 1.0.4 its icon and name are MICA). Open `http://server/app.apk` in your browser, download it and install it. When you first open the app, it scans the factory Wi-Fi for servers. Tap a server to connect. If the scan finds nothing, enter the address you use on the computer under "Or enter the address manually" and tap "Connect". **You do not need to install a certificate.** System updates do not require reinstalling the app. When a new app version is available, tap "Update" in the prompt. The app downloads it. Tap "Install" in the installer. The first time, follow the prompt to allow "Install unknown apps". If you tap "Later", the app stops prompting you about that version. You can use "Check for updates" in the menu at any time. If the server address changes, open the menu → "Server address (app)". Your phone's Back button first closes any open full-size photo, task details, project details or pop-up. With nothing open, it goes back a page. At the first page you see "Press back again to exit". Press Back again within 2 seconds to return to the home screen. On a full-size photo, spread two fingers to zoom in, pinch to zoom out and drag with one finger. There are also buttons below to zoom in, zoom out and rotate. Excel exports do not download in the app. Use a computer to export.
- **First use in a browser (iPhone or computer).** Follow your administrator's instructions to install the root certificate once. Open `http://server/install` for illustrated instructions in Chinese, Serbian and English. After that, the browser stops showing "Not secure".
- **Add to your home screen.**
  - Android Chrome: menu → "Add to home screen".
  - iPhone Safari: Share button → "Add to home screen".
  - Once installed, open it from your home screen like any other app.
- **Switch languages.** Choose 中文 / Srpski / English in the top right. On a phone, open "More".
- When a new version is available, a notice appears in the top right. Tap "Reload". The page waits for you to reload so you can finish what you are entering.

## 3. Sign in

**If the factory has more than one workshop**, the address opens "Plant overview". Each workshop has a card showing which team is on shift. Tap your workshop → "Enter" to go to the sign-in page. The workshop name appears at the top. Tap "Switch workshop" to return to the overview. Your phone remembers the last workshop and goes straight to its sign-in page next time. With one workshop, this step is skipped.

There are two ways to sign in.

| Method | Who uses it | How to sign in |
|---|---|---|
| **"Management account"** | Administrators, team leaders, deputy leaders and similar roles | Enter "Username / employee no." and your password. Either the username or employee number works. If an employee number was entered when the person was added, it is also the default username. You can change the username under "Account" in the roster to something easy to remember (for example, dejan). The employee number still works. |
| **"Personal account"** | Members | Choose your team → tap your photo → enter your personal password. Only teams from the current workshop are listed. |

- **First sign-in.** Use the "Default password" set by your administrator. It appears at the bottom of the sign-in page unless the administrator hides it. You must **change your password first** before you can continue. The new password must differ from the default password.
- **Language.** Choose one in the top right of the sign-in page. The system uses and remembers the language you choose on your first sign-in. It uses that language automatically next time. To change it after sign-in, use the right side of the top bar on a computer, or the first row of "More" on a phone.
  - Management account passwords must be at least 6 characters long.
  - Personal account passwords must be at least 4 characters long and may contain English letters, digits, or both. When signing in, changing or resetting a password on a phone, you can switch between letters and digits on the keyboard.
- After 5 wrong passwords in a row, the person's account is locked for 10 minutes. Other accounts are unaffected. Ask an administrator to unlock it if you need it urgently.
- If you forget your password, ask your team leader or an administrator to reset it. You must change it the next time you sign in.
- **Personal accounts** sign out automatically after 30 minutes of inactivity. If several people share a phone, use "Switch person" in the menu.
- To change your password, open the top-right menu (under "More" on a phone) → "Change password".

## 4. Pages at a glance

On a computer, use the top navigation bar. The top bar order is Home, Tasks, Projects, Equipment, Spare parts…, with Attendance and Schedule at the end (you only see what you have permission for). On a phone, the bottom tabs are "Home" / "Tasks" / "Projects" / "Equipment". The other pages (spare parts, attendance, schedule…) are in "More".

| Page | What it shows | Who can see it |
|---|---|---|
| "Home" | Overdue warnings, current and next shifts, who's on shift and handover | Everyone |
| "Tasks" | Task list, search, filters and task creation | Everyone (members only see their team's tasks and tasks they take part in) |
| "Attendance" | Each person's shift by day, leave, shift changes and overtime | Everyone |
| "Schedule" | "Shift calendar", "Team shift change", "Teams", "Shift times", holidays | Everyone (permissions determine what you can change) |
| "Projects" | "Projects" / "Scheduled inspections" / "Shutdown planning" | Everyone |
| "Equipment" | Equipment list and tasks for each piece of equipment | Everyone |
| "Spare parts" | Parts catalog, pending material, stock records, issues and Excel | Users with spare viewing permission, in the current workshop |
| "Admin" (drop-down) | "Workers", "Glossary", "Roles & permissions", "Accounts", "Audit log", "Settings" | System administrators (workshop administrators have access to the roster; team leaders can open the roster to reset members' passwords) |

> With multiple workshops, the current workshop appears beside the system name in the top bar. Home, handover, tasks, attendance, schedule, projects, inspections and equipment show only the current workshop (see section 12).

> "Roles & permissions" determines what each person can do (see [11.2](#112-roles--permissions)). The descriptions below use the default settings.

### 4.1 How the interface works
- The "Actions" column is on the far right of tables. On a computer, all buttons fit in one row. On a phone, the one or two most common buttons are visible. Tap "⋯" for the rest. The red "Delete" button always comes last.
- On phones, buttons at the top of the page have the same width and appear two to a row.
- On a phone, the shift calendar uses one character per shift (in Chinese: 白 / 中 / 夜 / 休; in Serbian: 1 / 2 / 3 / /, as on the factory attendance sheet). Press and hold to see the full name.

## 5. Members: everyday use

By default, members can see their team's tasks, **start and finish tasks they take part in**, and **take photos** for those tasks.

### 5.1 Find your tasks
- The bottom half of "Home" shows "Handover": "Received from previous shift", "Team to-do", "Done this shift" and "Done in previous shift" – the same four lists for every team.
- Tap a shift card near the top of "Home". The panel shows who is on shift and the tasks you are working on. Its title includes the date and shift, for example "11-25 Night – people".
- At the top of "Tasks", switch between **"My tasks" / "Team tasks"**. "My tasks" shows tasks you lead or take part in and is the default for members. "Team tasks" shows your team's tasks. Under "Team tasks", use "Person (all)" to see only the tasks someone led or took part in. You can type their name to find them. You can also search and filter by status or date.

### 5.2 Start and finish work
1. Tap a task card to open its details.
2. When you start work, tap **"Start"**. The status changes to "In progress", and the system records the start time.
3. When you finish, tap **"Done"**. In the "Confirm this work is done?" window, you can also write an optional **shift log** entry (for example, "Replaced 3 idlers. Another 2 are still noisy"). It is translated automatically and included in the export. Tap "Done" to record the finish time and who confirmed it.
4. If you tapped by mistake, use "Back to not started" under "More ▾" while the task is in progress.

> Once a task is "Done", only an administrator can edit it.

> **Choosing a time on a phone.** Tap the time field to open the phone's calendar and time picker. It works like setting an alarm and does not bring up a keyboard. Tap "Now" beside it to fill in the current time. The date format follows your phone's language and region settings.
>
> **On a computer, typing numbers is faster.** Type in the time field. The system shows how it read the date and time below the field. Press Enter or click elsewhere to apply it:
> - `11300810` → November 30 at 08:10 (month, day, hours, minutes; the current year is used if omitted). `202611300810` includes the year. `0810` means today at 08:10.
> - Formats with punctuation also work, including `11-30 8:10` and `30.11. 8:10`. In Serbian, `05110810` uses day-month order and means November 5. In Chinese, it means May 11. If you edit the text in the same shape the field shows (for example `12-09 00:00` to `12-09 00:01`), it is always read as the field's month-day, so month and day never swap in any language.
> - The year adjusts automatically when you log a December job in early January or book a job for next January in December.
> - If the input is not understood (for example, hour 25), a red message appears below the field and the previous value stays. You can still choose a time with the mouse.

### 5.3 Take photos
- In task details, tap "Take photo" to open the camera, or use "From gallery". On a computer, choose a file.
- Photos are compressed automatically before upload. The system keeps the time from the original photo's metadata.
- You can select several photos at once.

### 5.4 Shift log
Below the task details, use **"Shift log"** to write notes while you work. Examples: "Oil pump pressure 0.15 MPa, low. Replaced filter element" and "One seal missing. Waiting for stores".
- Write in any of the three languages. The system **translates automatically** into the other two and records who wrote each entry, at what time and on which shift.
- You can write as many entries as needed. After **handover**, the next shift can see all earlier entries in its new task and add more.
- **📝 N** on a task card is the total number of log entries for the task, including earlier shifts. You can see at a glance whether the previous shift left notes.
- If you made a mistake, you can delete your own entries. The deletion is recorded.
- You can write entries offline. They are stored on the phone and uploaded automatically when you reconnect. The shift is based on when you wrote the entry.
- You cannot write entries on finished or handed-over tasks. After handover, continue writing on the new task.
- In an Excel export, the entries are on a separate sheet, "Shift log".

### 5.5 Can't read the other languages?
The large text on each task is in your current interface language. The smaller text below is in the other two. "Original" shows what the person entered.

## 6. Team leaders and deputy leaders: assign and hand over work

By default, team leaders and deputies manage work for **their own team** and any teams shown together with it that day, such as the day team on the Day shift.

### 6.1 Home
Today’s schedule shows only the workshop’s main rotating teams when configured, normally Teams 1–4. Day-shift work from non-main teams, such as the regular day team, is grouped with that day’s main day-shift team. To-do, completed work and projects retain their existing permissions, original team and author.

Tap each section heading to expand or collapse it. This device remembers the state for your account and workshop. "Done in previous shift" follows "Done this shift" and shows work completed in the time shift immediately before the one being viewed, including across midnight. It does not mean yesterday or the team's last working shift. Task and project viewing permissions still apply.

- **Red overdue warning.** Normal open tasks more than 24 hours old from their first entry, or handed over 3 or more times, appear at the top in red. The administrator can change both limits. Work with a duration or maintenance plan uses its own deadline instead of these limits.
- **Shift cards.** See the team working now (all teams working together are listed, for example, "Team 3 + Day team") and the team taking over next. Two rows show the counts on shift, busy, assigned and free: **👔 "Managers"** (managers working now, see below) and **👷 "Electricians"** (team members, with counts for those on leave and on break).
  - Open a shift card and select an existing status badge to filter electricians. Select the managers count to see managers on shift. Select the same badge again to restore the full roster. This works on both phones and computers.
  - **Managers** can assign tasks to all teams in the workshop. Their role has "Create tasks" set to "own workshop" or "whole plant", as with workshop administrators. They do not follow a team schedule. **Set a personal cycle for each under "Workers" → "Long-term schedule"**. For example, use a 7-day cycle of Day Day Day Day Day Off Off and offset day 1 so their days off differ. The system uses this to tell whether they are on shift. The list of people warns you if anyone has no schedule. **Team leaders and deputy leaders are not managers**: even if their "Create tasks" covers the whole workshop, they are listed with the electricians on shift and counted with them.
  - Tap a card to see **who is on shift**. The **managers on shift** appear first, then each person grouped by team, with their photo, status and open tasks. Team leaders and deputies come first in their own team, tagged "Team leader" / "Deputy".
  - **"Busy"** means the person has a task in progress in a shift they are working. **"Assigned"** means they only have tasks that have yet to start. **"Free"** means they have neither. All three count toward the on-shift total. When overtime or custom hours carry work across shifts, tasks from both shifts count. Bookings count once they become visible.
  - Unfinished tasks from earlier shifts are marked in red as **"N left over"**. Tap the label to see up to five tasks, then tap a task to open its details. Tasks from future shifts are ignored.
  - **"Leave" / "Absent"** and **"On break"** reflect attendance. For custom hours, the drawer may show "On break, back at 14:00", for example at lunch. People on break are excluded from the on-shift total and can still be selected for tasks.
  - A person whose hours run into the next shift (for example, Day 7–12, 14–17) also appears on the next shift's card (Middle), with "until 17:00". They count as on duty on Middle and can be assigned tasks. After 17:00, they no longer count.
  - Tick people to use "Add a task for selected (N)" or "Add overtime".
  - Tap "Why?" by a name to see why the person is working that shift today (see 9.6).
- **"Handover".** See "Received from previous shift", "Team to-do" and "Done this shift". By default, you see your own team, while administrators see the team working now. If you are viewing a shift that is not on duty (for example, your team is off and you see its next shift), a label appears beside "Handover", for example "Viewing: Team 1 Night 11-25 · next shift". "Done this shift" then lists the last shift that team worked, and its first line says which day and shift.
- **"Today's schedule"** is below the shift cards. It starts collapsed and remembers whether you left it expanded. It shows each team's shift today. **Tap a team to see its handover below.** Tap "Back to current" when you are done.

### 6.2 Create a task
Open "Tasks" or "Home" → "New task".
- **"Work".** Write in any of the three languages. The other two translations appear a few seconds after saving.
- **"Type".** Choose "Breakdown repair" / "Planned maintenance" / "Inspection" / "Other". The default is "Other". Tasks from scheduled inspections are automatically set to "Inspection". Equipment statistics use this type. **Choose "Breakdown repair" when fixing equipment that broke down.** Task cards show breakdown repair and planned maintenance labels.
- **"Equipment"** (optional) links the task to a piece of equipment.
- **"Lead" and "Workers".** You can choose anyone on duty in this workshop on this shift, from any team. That includes people "On break" at lunch and people whose hours overlap this shift (for example, members of the day team working 06:00-18:00 can be selected on Middle from 15:00-18:00). For anyone on leave, off or on another shift, arrange for them to work this shift in "Attendance" first. System and workshop administrators can select anyone within their scope.
- **Suggest people.** Below “Workers”, click “Suggest people ▾”. It lists the people you can assign in this shift, ranked by the last year of records: how often they worked on this equipment / part, average hours, similar jobs, same task type, and whether they are “Busy / Assigned / Free” now. Click a name to add the person (they become the lead if there is none). It is only a suggestion based on the records in the system; more records make it more accurate.
- **Who can create tasks.** The main team's leader and anyone working this shift whose role allows "Create tasks".
- **"Status".** You can create a task as "In progress" or "Done" to record work that has already happened.
- Fill in "Start", "Finish", "Open issues" and "Photos" as needed. "Finish" cannot be later than now.
- The system assigns the task to a shift automatically:
  - If you are working now, the task appears in this shift's handover. If your team does not work this shift (for example, a day team member working at 16:00 during Middle), it goes to the main team's handover on Middle. The form shows this.
  - If you enter it within 2 hours of finishing your shift, it goes to the shift that just ended.
  - After that, it goes to your team's next shift.
  - If a job must be done on a certain shift (for example, Day), use the booking option below and enter a planned start during that shift.

**Plan work ahead** (for example, maintenance with the power switched off tomorrow at 08:00)

1. Turn on "Book for later (show on handover when due)". Fill in "Planned start" (within the next 60 days) and "Show early (min)". For example, enter 30 minutes to make it appear in the to-do list at 07:30.
2. Under "Assigned team", choose "Fixed team" and check the shift preview. The planned start determines the shift. If the team works then, the task goes to that shift. If the team does not work that shift but you or the team are still on duty (for example, a day team member booking work for themselves at 16:00 during Middle), it goes to that shift's main team. If the team is off, it goes to its next shift. Team leaders, people on shift allowed to create tasks, and workshop administrators can also choose "Main team on duty then". That shift's leader assigns the workers. If the preview shows "No main team is on duty then. Choose a fixed team.", choose "Fixed team".
3. After saving, expand "Upcoming bookings (N)" in the relevant team's handover to see the booking. At the display time, it moves to "Team to-do" automatically. If it has not started by the planned start, it appears at the top in red. The next shift's card shows how many bookings have yet to reach its to-do list.
4. For an ordinary task that has not started or been handed over, open its details and tap "Edit" to change the booking. Turn off the booking switch to make it an ordinary task again. Use "Discard" to cancel the whole task.

### 6.3 Edit tasks and correct translations
- In task details, tap "Edit" to change the work, people, times or open issues.
- If you change the original text, the system asks whether to "Translate again" or "Keep translations".
- If a translation is inaccurate, use "Correct translation" to edit it. Edited translations are marked "Corrected". Machine translation will not overwrite them.

### 6.4 Hand over work between shifts
One job forms one handover chain, with each shift working on one part. If your shift cannot finish the job:

1. In task details, use “Add entry” under “Shift log” to record your progress and anything the next shift should know.
2. In task details, click “Hand over”, or select several tasks under “Handover” on the home page and click “Hand over selected”.
3. Confirm the suggested receiving team or choose another team. “Own team (next shift)” sends the job to your team's next shift. To hand it over to another workshop, select its team under “Other workshops”.
4. For work in progress, “End of this stage” defaults to the current time or to the end of the shift if it has already ended. You can change it: no earlier than the start and no later than now (if you stayed on overtime, set it later). If you choose "Own team (next shift)", the new stage appears in handover only at your team's next shift. Optionally enter a “Handover note”, which appears as the open issue on the receiving task.
5. Your shift's stage becomes “Handed over”. The next shift gets a new stage marked “Not started”, sees the original content, translations, photos and shift log, assigns its workers and clicks “Start” when work begins. Work the previous shift had already started arrives as “In progress” and the first button is “Continue work”: click it when you take over and pick the start of your stage (default now); if you go straight to “Done”, pick the start time in the completion window. “Work stages” in task details shows each stage's shift, workers, status and hours, along with the total hours.
6. **Edit a stage**: in “Work stages”, tap “Edit” next to a stage to change its start / end, lead and participants. Handed-over and done stages can be edited only by people allowed to edit done tasks (administrators by default); a stage in progress is edited as usual.
7. **Time per person**: everyone counts from the stage start to its end by default. If someone left in between (e.g. lunch, worked morning and afternoon), in “Edit” tap “Set own time” in their row and enter the periods they actually worked (up to 4, within the stage). If still working, leave the last end empty (= to the end of the stage). “Whole stage” goes back to the default. The stages show each person's hours and the person-hours total.
8. **Jobs that take several days ("Stop for today" / "Continue work")**: the job is not handed to another shift; the same job is continued another day, possibly by other people (e.g. lifting work only the day shift may do). At the end of the day choose "Stop for today" in the task details and enter today's end time (default now). The task stays "In progress", the card shows "⏸ Stop for today 14:50" and those people no longer count as busy. If you come back the same day, choose "Resume today" under "More ▾". The next day choose "Continue work" on the same task (the first button in the details is always the next step: "Start" when not started, "Stop for today" while in progress today, "Continue work" when stopped or left from yesterday; the second button is always "Done"): confirm when the previous round ended (default the stop time, or the end of that shift if nobody stopped it; you can change it). A new "Round 2" opens in the edit form: pick the lead and workers first, and press "Start" when work begins. Another team can also continue; the new round then belongs to that team. Earlier rounds show "Continued", and "Work stages" lists every round with hours per person and the total. "Continue work" does not count as a handover. Normal work uses the first entry time for overdue checks; work with a duration or maintenance plan uses its planned deadline. A project or inspection sub-task that can be handed over is still handed over automatically to the team on shift 30 minutes after the shift ends, even after "Stop for today" (that round ends at the stop time); turn off handover to keep it in your team. Both buttons need a network connection.

- The red overdue warning shows how often a task has been handed over ("Continue work" does not count). Large jobs spanning several days that split into many parts can also use "Projects".

- **Tasks that cannot be handed over.** Turn off "Can be handed over" when you create or edit a task to keep it with your team. It has no "Hand over" button. On the home page handover, its checkbox is grey and cannot be ticked. The card shows "🔒 not transferable", and it is never handed over automatically. A project's sub-tasks follow its setting.

### 6.5 Discard tasks
If a task no longer needs doing, use "Discard" under "More ▾" in the task details. **Enter a reason.** Once discarded, the task cannot be edited.

### 6.6 Other things team leaders can do
- Attendance: record leave, change shifts, batch assign and add overtime for their team (see section 8).
- Schedule: use "Team shift change" for their team or swap with another team (see section 9).
- Projects and scheduled inspections: create them for their team (see section 7).
- Equipment: add or edit equipment.
- Worker roster: **reset personal passwords** for members of their team who use personal accounts.
- Export to Excel: export their team's tasks and attendance.

## 7. Projects and scheduled inspections

Both are tabs on the "Projects" page. The "Shutdown planning" tab also holds monthly shutdown times and work waiting for maintenance.

| | "Projects" | "Scheduled inspections" |
|---|---|---|
| Used for | A large one-off job with several steps, for example "1# ball mill overhaul" | Routine work on a fixed cycle, for example "Check conveyor idlers every Monday" |
| When tasks are created | Immediately when you create the project | Automatically when due |
| When the work is finished | When all sub-tasks are done or discarded | Each dispatch is completed separately. The inspection stays enabled. |

### 7.1 Projects
1. Open "Projects" → "New project". Enter "Project name" in any of the three languages (it is translated automatically), set "Due" and choose whether "Can be handed over" applies. Projects with it off are marked "no handover".
2. Add sub-tasks and choose who gets each one:
   - **"To a team".** Its leader assigns the workers.
   - **"To a person".** This person leads the task. It belongs to their team from the next shift they work. The picker shows each person's next shift.
3. Sub-tasks are ordinary tasks in the relevant team's handover. The task card shows "📁 Project name Done/Total".
4. If someone is off or on leave, use "Reassign" to send the sub-task to another person or team.
5. For projects that can be handed over, unfinished sub-tasks go automatically to the team on duty 30 minutes after the shift ends. For other projects they stay with their original team and cannot be handed over manually.
6. When every sub-task is "Done" or "Discarded", the project closes automatically. Adding a new sub-task reopens it.
7. **"Planned start".** When creating a project, you can set the start time (for example, next Monday at 08:00) and "Show early" (30 minutes by default). Until the show time, sub-tasks stay out of the handover to-do list and do not count toward people being busy. The project page and task card show "⏰ Starts 12-01 08:00". Sub-tasks belong to the shift that covers the start time. Changing the start time in project details also changes sub-tasks that have not started. If you leave it empty, they appear immediately.
8. Tapping "📁 Project name" on a task opens the project.

Team leaders can only assign sub-tasks to their own team and teams shown together with it. Administrators can assign any team.

### 7.2 Scheduled inspections
Enter "Fixed inspection items (optional)" directly in the inspection editor to generate them on every dispatch. There is no need to add the same items to each project. Edits affect future dispatches only. "Shift adds items itself" can also include fixed items; leave them empty for variable work such as LOTOTO, and add actual work during the shift.

1. Open "Projects" → "Scheduled inspections" tab → "New inspection".
2. Enter the work and choose the **"Schedule"**:
   - Daily or every N days.
   - One or more weekdays.
   - Three times a month: on the 1st, 11th and 21st at the selected time. This is not an interval of 10 days.
   - One or more days of the month. For 29–31 in a shorter month, the last day is used.
   - One or more dates in the year. You can repeat every N years.
   - "By shift" (Day / Middle / Night, every N shifts).
3. Choose **"Assign to"**:
   - "The team on shift at that time".
   - Or "A fixed team". If the team is off, the inspection goes to its next shift. You can select workers in advance.
4. While editing, check the "Next 5 times" preview below to make sure the times are right.
5. You can add **"Sub-items"**. Each dispatch creates a project automatically, with a sub-task for each item. You can choose a different team or person for each. This works for jobs such as a monthly equipment inspection with 5 items.
   - **For work with no fixed count (for example, switching power off and on):** turn on "Shift adds items itself", choose "By shift" and set it to every 1 shift. At the start of each shift, a folder 📁 Switching power off and on · "Done 0/0, 0 left" appears in "Team to-do" under handover on the home page. Tap "+ Add item" on the right each time you switch power off or on and write what you did. Tap the left side of the folder to see project details and all items added this shift. Open an item to start or finish it, assign people or write a log, just as for any other task. Items are grouped in the folder in the to-do list. When all are done, the folder moves to "Done this shift". If the shift ends with no items, the folder closes automatically as "None this shift". Unfinished work goes to the next shift if handover is enabled. Team leaders and people allowed to create tasks on the shift can add items.
   - **"Starting".** You can set a start date for any schedule. Nothing is dispatched before that date.
6. Use "Dispatch now" to dispatch once immediately. The dispatch history shows who got each dispatch. If it had sub-items, use "Open project".
7. Once an inspection has been dispatched, it cannot be deleted. Turn off "Enabled" when it is no longer needed.

Team leaders can only manage inspections assigned to their own team as a fixed team. They can view the rest.
- **"Can be handed over" switch.** Turn it off to keep generated tasks (or projects, if there are sub-items) with the assigned team. They cannot be handed over. The inspection list shows "not transferable" below the name of these inspections.
- **Completion plan.** For large inspections that cannot be finished in one shift (for example, checking all cable trenches), choose "Expected duration" and enter the number of days. Each dispatched task (or the project and all its items, if it has items) counts the dispatch day as day 1. There is no overdue warning on the home page before the deadline; it turns red only if unfinished by then. The default is "Regular work", with the existing rules. Changes apply only to future dispatches; already dispatched work stays as it is (change it on the task or project itself under "Completion plan"). In the inspection list, such inspections show a "N-day duration" tag.
- **Show early.** To let the incoming shift see the work at the handover meeting (06:45, 14:45, 22:45), set "Time" to that shift's start (e.g. 07:00) and "Show early" to 30 min: it is dispatched at 06:30, appears straight away in the day shift's "Team to-do" and belongs to the day shift, instead of going to the night shift that is still on and being handed over automatically at 07:30. The preview shows "in to-do from 06:30" under each time, and the list shows a "30 min early" tag. The default 0 dispatches exactly at the time.

### 7.3 Long-running work and work waiting for monthly shutdown

When creating or editing a task or project, choose its "Completion plan":

- **Regular work:** keep the existing overdue rules.
- **Expected duration:** enter the number of calendar days, such as 30 or 60. The day the plan is set counts as day 1; a future booking or project counts from its planned start. Until the due date ends, the usual hour limit and repeated handovers do not trigger overdue warnings. Work stays in the normal current-team to-do list; there is no separate home-page work-plan section. Ordinary edits, handovers and continuing work do not restart the clock. Changing the number of days keeps the original start date.
- **Wait for monthly shutdown:** register the work before the shutdown time is known. It stays in the task list and the shutdown waiting list, without entering current to-do lists, counting people as busy or showing overdue warnings.

Once the time is confirmed, a workshop administrator or someone with workshop-wide project management permission opens "Projects" → "Shutdown planning" → "Add shutdown time" and enters the start and finish, including hours and minutes. Use factory local time. For example, 10 January at 08:30 to 11 January at 18:00. Work appears in the appropriate team's normal to-do list at 08:30 and becomes overdue only if unfinished when the end time is reached. Existing waiting work is linked automatically; either the work or the shutdown can be registered first, without creating duplicate tasks.

Only monthly shutdown remains. Existing annual shutdown work and periods are combined into monthly shutdown, keeping their records and links. Existing date-only periods retain their original time range and can be edited to precise times.

Sub-tasks share their project's completion plan. Edit the project to change it. The system prevents moving or deleting a shutdown period if that would hide work already started.

For work only done on regular day shifts, turn off handover, use "Stop for today" when finishing for the day and continue the same work next time. For work passed between shifts, leave handover enabled. Both keep the same deadline.

## 8. Attendance, shift changes and overtime

"Attendance" is a table with one row per person and one cell per day. It shows the shift (Day / Middle / Night / Off), leave and other statuses.

- **Everyone follows the schedule by default.** You only need to record exceptions.
- Tap a cell to change it to "Present" (choose "Actual shift"), "Leave", "Sick", "Absent" or "Off", or use "Reset to schedule". The cell also shows **which tasks the person worked on that day**.
- **If you choose a team to cover and leave the shift empty, the person follows that team's schedule.** They work its shifts and take its days off. For example, use "Batch assign" to set someone to cover Team 4 for several weeks with no shift selected. If you choose a shift, that shift applies.
- When marking someone present on their day off without assigning them to cover another team, you must choose a shift. Otherwise, the system displays "Name is not on duty that day; choose a shift" (with the worker’s name) and does not save.
- Tap "Why?" in the top right of the cell pop-up to see how the result was worked out (see 9.6).
- **"Batch assign".** Set attendance for several people across consecutive days at once. To cover Team 2 on the Night shift over a weekend, select the people and dates, then "Present" and Team 2 under "Covering team".
- **Swap two people's shifts.** Use "Swap this day's shift with" and "Swap" to swap on a specific day, including across teams or with someone who is off.
- People helping another team appear as "Support" in that team's table.
- **"Add overtime".** Set when overtime ends after a shift for selected people or the whole team. The home page's list of people shows "overtime until HH:mm". The attendance table and export show the overtime hours.
- The ⏱ in a cell means custom hours (for example, 7–12, 14–17). Hover to see the exact times.
- **Monthly attendance sheet** (administrators). It uses the same format as the factory HR sheet (Year / Month, dates and weekdays, name in column A and Sap No. in column B, one row per person, one cell per day, grouped by team).
  - **"Download monthly sheet".** Choose the month in the top left first. The downloaded sheet already contains each person's attendance for each day from the schedule and any edits. Change only cells for leave, shift changes or other exceptions, then import it.
  - The attendance in "Export to Excel" uses the same format, with one sheet per month.
- **"Import attendance"** (administrators). Import the **factory's monthly attendance sheet** directly (one row per person and one column per day).
  - If the sheet has a year and month (Year / Month) or dates, the system uses them. For older sheets without a year or month, it uses the month selected at the top left and the order of the columns, even if the date numbers in the headers are wrong. It checks the weekdays against the sheet. A mismatch means the wrong month was selected.
  - Sap No. is matched to the employee number in the roster. Without Sap No., the name is used. People with the same name need Sap No.
  - Entries such as `1-8h`, `1-10h` and `1-12h` are read as shifts only (1 = Day). The number of hours is ignored.
  - Fill in each person's **employee number** in the roster first (= Sap No. in the sheet).
  - `1 / 2 / 3` = Day / Middle / Night (**Night counts on the day it ends**, as on the factory sheet), `/` = Off. AL, UL, BT and all PL codes… = Leave, SL, SLI, SLP = Sick, PH, RH, SH = Off, EH = Present, RW = Absent. The attendance cells show codes such as AL and SL as written.
  - Cells matching the schedule are not stored. Differences (leave, coverage, shift changes and so on) are saved as edits. Empty cells change nothing. Importing the same sheet twice gives the same result.
  - An unrecognized cell (for example, a typo) or an employee number missing from the roster blocks the whole import. The system gives the row, employee number and day. Fix the sheet and import it again.
  - The old system template still works (one entry per row with date, employee number, name, status, shift and note).

Team leaders can edit attendance for their own team and arrange for people from other teams to work with them. Administrators can edit anyone's attendance. All changes are recorded.

## 9. Schedule

> **Night counts on the day it ends**, as on the factory attendance sheet. The shift from 11-21 23:00 to 11-22 07:00 is the **11-22** Night shift. The order within a day is Night → Day → Middle.
> After 23:00, "On shift now" on the home page already shows the next day's date. The calendar, attendance, exports and statistics all use this rule.

### How to change the schedule? (Four ways)
Expand "How to change the schedule?" at the top of "Schedule" or "Attendance" to see the four ways to change the schedule. Use "Open" to go there directly.

| | Long-term (continues to apply) | On specific days (applies only to those days) |
|---|---|---|
| **Team** | Team cycle: "Schedule" → "Teams" | Change a whole team's shift or swap two teams: "Schedule" → "Shift calendar" → "Team shift change" |
| **Person** | Move to another team or set a personal cycle: "Workers" → "Long-term schedule" | Leave, cover another team, change shift, batch assign or swap two people: "Attendance" |

**Priority:** person on a day > personal long-term schedule > team on a day > team long-term schedule. For example, if the day team is changed to Off, people on personal cycles still work their own schedules. If a person's attendance is edited, that record takes priority.

On "Schedule":

### 9.1 Shift calendar
See which shift each team works each day. Warnings for the month appear at the top, for example if a shift has no team or two main teams are on the same shift.

- Small text below a cell:
  - "was: Middle" means the shift was changed.
  - "7-12 14-17" means custom hours.
  - "by members" means the team itself is off but some members were assigned individually, so the team counts as working this shift. **If the team has a "Team shift change" that day, it takes priority.** If the team was set to Off, it stays off. People assigned individually still work and appear with the main team on the shift.
- Tap a cell to open "Team shift change" if you have permission. Expand "Why?" at the top of the pop-up. If you cannot change shifts, tapping the cell opens the explanation directly (see 9.6).

### 9.2 Team shift changes (temporary)
- **Move the whole team to a different shift on selected days.** Choose Day / Middle / Night / Off or "⏱ Custom hours" (for example, 07:00–12:00, 14:00–17:00).
- **Swap two teams** for selected days. Swap again to switch them back.
- Use "Back to schedule" to undo a change.
- After saving, the system lists **anyone unaffected** on those days. Their personal cycle or attendance record takes priority. It also shows if any shifts have no team.
- The home page, handover, default attendance and inspection dispatch follow the new schedule. After you save, the system warns you if any shift is uncovered.
- Team leaders can change their own team. For a swap, one of the two teams must be their own.

### 9.3 Teams (administrators)
- **Set a cycle for each team.** Set its length in days, the shift for each day and which date is day 1.
  - Quick fill options: "Four-team rotation (8 days)" (Day Day Middle Middle Off Night Night Off, with a day off after Middle and Night counted on the day it ends), "Mon–Fri day shift" and "One day off per week".
  - Use ⏱ in the top right of any day to set specific hours. Split them into periods if needed (for example, morning 7–12, afternoon 14–17). A period crossing midnight (for example, 22:00–06:00) counts as the Night shift that starts the previous evening. Put it first.
  - Tick "Off on holidays (working weekends use the main shift)" to take holidays off and work as usual on make-up workdays.
- **"Type".** Choose "By cycle" or "No fixed schedule (only by team shift changes)". Teams without a fixed schedule are normally off and work through shift changes or individual assignments.
- **"Main team".** These are teams like 1–4, shown separately on the home page. Other teams (day team or temporary teams) are shown with the main team on the same shift. Leaders on both sides can manage each other's tasks.
- **"Temporary team".** Set when the team is valid. It is off outside that period.
- A name in any of the three languages is enough. The system translates it automatically.
- You can delete teams that have never been used. For teams that have been used, set an end date.

### 9.4 Personal long-term schedule
Some people work a different schedule from their team (for example, their days off differ). Go to "Workers" → "Long-term schedule" for that person. Set a "Personal cycle" or move the person to another team from a chosen date. Earlier attendance stays the same. Team shift changes do not affect people on a personal cycle.

### 9.5 Shift times and holidays (administrators)
- "Shift times" sets the starting times for the three shifts (default 07:00 / 15:00 / 23:00). Night runs from the previous day's "Night shift starts" to the current day's "Day shift starts".
- "Holidays / make-up workdays (day team)" applies to teams that take holidays off, such as the day team.

### 9.6 Why? (How a shift was worked out)
Access to "Why?" comes from **"See why a shift is scheduled (“Why?”)"** under "Admin" → "Roles & permissions". Choose "own team" / "own workshop" / "whole plant" / "no". By default, team leaders, deputy leaders and workshop administrators have workshop access. Members do not have access.

Several things can affect the shift a person works on a given day: team cycle, holidays, team shift changes, personal schedules, moving teams and edits in Attendance (leave or covering a team).

If a result is unclear, tap "Why?". It lists each step **in the order it applies**, for example:

1. Roster: in "Team 1"
2. Follows the schedule of "Team 1"
3. Day 5 / 8 in the cycle: Night
4. Attendance record (edited by hand): Present · covering "Team 4" — Set by Administrator at 11-25 14:18, Note: Team 4 is short-staffed
5. Covering "Team 4" with no shift given → Team 4's shift that day: Middle
6. Middle: "Team 4" shown on its own

- **Yellow steps** changed the previous result (shift change, leave, coverage, holiday and so on). These usually show the reason you are looking for. Each lists who set it, when and any note.
- To make a change, use a link after the step, such as "Edit attendance", "Edit this change", "Edit long-term schedule", "Edit team schedule" or "Edit holidays". It opens the edit window for that person, team or day. Links appear only if you have permission. To undo the change, use the reset button in the window ("Reset to schedule" for attendance, "Back to schedule" for a team shift change).
- Find the explanation in three places: a cell in Attendance, a cell in the shift calendar or a name in the home page's list of people.

## 10. Equipment

"Equipment" lists "Equipment code", "Name", "Area", "Model" and "Note".

- **"Add equipment".** Equipment codes must be unique. Name, area and note can be entered in just one language. The system translates the other two after saving. Editing a translation keeps your edit. Editing the original triggers translation again.
- When you create or edit a task, you can select equipment. The task card shows "⚙ Code Name".
- Under “Actions”, open **“Components” → “Add part”**. Enter a name in one language. The system translates empty fields after saving. You can also enter a “Model” (saved as typed, not translated), a “Manufacturer” (used with the model to find the matching spare, see “Spare parts → Alerts”), tick “No spare needed” and add one “Photo” (on a phone you can take it directly); click the small photo in the table to enlarge it, and the model is also shown when you pick a part in a task. Use “Edit part” to edit the names, model and photo and clear any fields you want translated again. Use “Move up” and “Move down” under “⋯”. Use “Deactivate” for a part linked to a task and “Delete” for an unused part.
- **Documents (drawings, manuals).** Under “Actions”, click **“Documents”**. Everyone can view and download; uploading and deleting needs the role permission “Equipment documents (upload, delete)” (the administrator assigns it under “Admin → Roles & permissions”). Choose the type (Manual / Drawing / Other), optionally a title, then “Upload” and pick the file (PDF, Word, Excel, text, image, DWG / DXF, ZIP, max 200 MB). The system reads the text from PDF, Word and text files (“Searchable”); images and scanned PDFs are only stored (“Not searchable”).
- Choose **“Copy parts from another equipment”**, pick the source equipment and click “OK”. The system adds its active parts that are missing from this equipment (with their model and photo).
- If task details show **“AI guess”** next to “Part” or “Fault”, click “Edit” to open “Edit task”. Change or clear “Part” and, for a breakdown repair, “Fault category”, then click “Save”. The system preserves manual selections and carries them forward on handover.
- Click the **task count** to see that equipment's tasks (open / all).
- **"Export Excel".** Each language has its own column so Serbian colleagues can check the entries.
- **"Import Excel".** Rows are matched by equipment code. Existing codes are updated and new codes are added. Check the file, then confirm. One bad row blocks the whole import.
  - Headers can be in Chinese, Serbian or English.
  - To specify a language, use a header such as "Name sr". A column with no language uses the current interface language.
  - In the Excel “Parts” column, separate names with `,`, `，` or `、`. Export lists active parts. Import matches names in the column’s language, adds missing parts and keeps existing ones.
- Equipment linked to tasks cannot be deleted. If it is no longer used, untick "Active (untick = inactive, can no longer be chosen in tasks)". It will no longer be available when creating tasks.

Administrators, team leaders and deputy leaders can manage equipment by default. Everyone can view it.

### 10.1 Equipment statistics
Next to the "Equipment" page title, switch to **"Statistics"**. Administrators, workshop administrators, team leaders and deputy leaders can view it.
- Choose a period. The default is the last 90 days. Use "Last 30 days", "Last 90 days" or "Last 365 days".
- The four counts at the top are "Breakdowns", "Equipment with recurring breakdowns", "Open" and "Equipment without tasks" for the selected period.
- **"Most breakdowns"** shows the top 10. Longer bars mean more breakdowns. Pay attention to equipment marked "⚠ Recurring". It had 3 or more breakdowns within 30 days.
- **"All equipment".** For each piece of equipment, see the counts of breakdown repairs, planned maintenance, inspections and other tasks, open tasks (and overdue tasks), average time to fix (from entry to completion), work hours, handovers, shift log entries and the last task. Click a column heading to sort.
- **Click any piece of equipment** to see its jobs in time order. Each shows type, status, which shifts handled it, time to fix and each shift's logs (what they changed or found). Click the number to open the task.
- “Breakdown by part” shows “Breakdowns”, “Planned maintenance”, “Total”, “Open” and “Recurring”. A part is flagged at 3 or more breakdowns within 30 days. Tasks without a part appear under “Unclassified”. “Fault category” lists the breakdown count in each category.
- A job counts once even if it was handed over several times. The last segment supplies the part and fault category.
- **“Export Excel”** uses the current interface language. The “Task chains” sheet includes “Parts” and “Fault category” columns.

### 10.2 Spare parts

Open "Spare parts" in the top navigation, or "More" on a phone. There are three tabs: "Parts catalog", "Stock records" and "Issues". Members can view their workshop's stock and request material for their own tasks. Catalog management, stock confirmation, counts and Excel operations require the relevant permissions. System administrators can authorize designated stock handlers in Roles & permissions.

Create the part first, then receive stock into a location. When adding or editing a part, "Name" and "Model" have a red asterisk and must be filled in (if you do not know the model yet, enter "待确认", "未知" or "-": the part saves, the catalog still shows "Missing: model" and the check keeps reminding you; "/" or "*" also save, but the system treats them as a real model and stops reminding). Main technical parameters, manufacturer and applicable equipment may stay empty. Also choose the unit; photos are optional and an empty code is generated automatically. The location has three boxes: "Store / area" (required), "Shelf" and "No." (optional), saved as for example "Main store / A / 12". Store names already used in the workshop are suggested, and the part's existing locations are listed below; click one to fill it in. One code can have several locations, with a total shown. Editing catalog information never overwrites stock. **Units** are pcs, set, unit, m, kg and l, chosen when adding or editing a part; a part that has never been received can also change its unit in the "Receive" dialog, but not after the first receipt. Pcs, sets and units use whole numbers; metres, kilograms and litres allow decimals. Negative stock is not allowed.

The details drawer has separate "Main technical parameters" and "Manufacturer" fields, with long parameters wrapping in full. Keep the model, parameters and manufacturer as recorded in the source. Equipment selectors and details show area, equipment code and name. Check the workshop and area for equipment with the same name. An installed quantity describes the equipment configuration and is not warehouse stock.

**Data to complete:** apart from the name and model, the manufacturer, main technical parameters and applicable equipment may stay empty for now. In the parts catalog each row shows what is missing (e.g. "Missing: manufacturer, parameters, equipment"; an empty model is shown too). In the "Data: all" drop-down on the toolbar choose "Data to complete" (anything missing) or just "Missing manufacturer", "Missing parameters" and so on. Once you fill a field its tag disappears at once, no check needed. To fill many parts at once: filter them, click "Export inventory" in "Excel import / export" (only the filtered parts are exported), fill in manufacturer, parameters etc. in the first sheet, then choose "Import part details", upload it, review and confirm — only the part data changes; quantities in the sheet do not change stock. On a computer, if you may edit parts, clicking the tag opens the edit form.

**Task material is issued only once:**
1. Link the part to the ball mill in its applicable equipment. Choose the ball mill when creating a maintenance project; sub-tasks inherit the equipment. Task details recommend its parts, with an option to search all parts.
2. In task material, search a model such as `6ES7532-5HF00-0AB0`, select a location and quantity 1, and press "Request material". This reserves availability. The task and stock page show the same pending request; it is not yet an issue.
3. An authorized handler presses "Confirm issue" on that request. Repeated confirmation, retrying or confirming from another entry point does not deduct again. Do not register a second manual issue for the same task use: the system returns the existing record. Explicitly add further material, with a reason, only when another item is actually needed.
4. With 5 on hand, requesting 1 gives 5 on hand, 1 reserved and 4 available. Confirmation gives 4 on hand, 0 reserved and still 4 available. Cancelling a pending request releases its reservation.
5. Return unused, serviceable material against the original issue, up to its remaining quantity. Handovers and continuing work retain the complete task-chain material history without another deduction. Equipment matching is a recommendation and never issues material automatically.

Manual requests on the stock page use the same confirmation flow. Counts record the actual quantity and a reason, creating adjustment records rather than overwriting history. Counts cannot reduce stock below reserved quantities. Location transfers keep the total unchanged. Authorized corrections reverse receipts, counts or transfers while retaining the original record; issued material uses returns.

**Excel:** download the current-language `.xlsx` template, fill it, upload for preview, review errors with original row numbers, then confirm. An invalid batch writes nothing. Catalog, initial stock and counts are separate modes. Catalog updates do not change quantities; initial stock is only for unused locations and the same batch cannot be applied twice; count sheets carry a version and must be rechecked if stock changed after export. Enter codes as text to preserve leading zeros. Export stock details / totals, movement records and count sheets. Catalog templates and inventory exports include technical parameters and manufacturer. Older catalog templates without these columns remain usable; blank update cells do not clear existing information.

**Review and merge existing duplicates**

Run the self-check in spare issues and select Duplicates only. It compares active parts in the current workshop. A shared manufacturer and order number or identical names, model, manufacturer and nonempty specifications are strong indications. Order numbers are optional. Matching names and models or the same model from different manufacturers can also require review. Self-check never changes stock.

Select Review merge and choose the code to retain. For different parts, record a note and resolve the issue. Conflicting manufacturers, part numbers or units, invalid equipment and inconsistent ledgers block confirmation. Managers can preview. Confirmation also requires stock adjustment permission. Recheck if the data changed.

The primary record keeps its details and minimum stock. Empty fields are filled and equipment links combined. Stock and reservations add up within each bin. Usage records and movements are retained with their historical quantities. Search an archived code to find the primary spare and use its code for future imports. Duplicate issues refresh automatically. Verify that both physical quantities are real before confirming. There is no direct undo.

**Importing spares without codes**

Enter a name and model for new or uncoded spares. Manufacturer, manufacturer part number, technical parameters and equipment are optional. Format codes and part numbers as text to preserve leading zeros.

An order number can appear in the model or the manufacturer part number column. For example, the preview keeps the model `6GK7 542-5FX00-0XE0` and shows the detected number `6GK7542-5FX00-0XE0`. Only supported, complete Siemens formats can fill an empty number automatically. Check candidates with missing manufacturers, incomplete numbers or conflicting suffixes. Existing stock is never merged automatically.

If a note line begins with “Possible duplicate”, confirm a separate new spare or enter a verified spare code even when no candidate was found. Notes never establish a match. Equipment models can match either spare field. A manufacturer supplied on an equipment part must also match.

A supplied spare code takes priority within the current workshop. Without a code, a unique active match by manufacturer and part number, then by name, model and manufacturer, fills empty fields and preserves minimum stock. An unflagged row with no candidates gets a new code. For uncertain matches, choose an existing spare or confirm a separate one and preview again. Inactive candidates cannot be selected. If more than 50 matches exist, specify the verified code in Excel.

Compatible rows for one spare combine equipment links. Resolve conflicting values in Excel. Append is the default. Replace removes unlisted links only when equipment is supplied. Check source rows and link changes before confirming. Preview again if related data changed. Catalog imports leave quantities and reservations unchanged.

**Issues and manual self-check**

Open "Issues" to review "Needs review" findings, switch to "Resolved", or search problems, sources and notes. Each record retains the original problem, source file / worksheet / row and source data. Authorized managers can use "Add note" for a new finding, then "Notes and status" to record the result, link the relevant part or equipment and change its status. "Edit part" opens the actual catalog record so its parameters, manufacturer or equipment links can be corrected. Editing an issue note alone does not change the catalog or stock.

**By type and in bulk**: the "All types" dropdown lists how many items of each kind match the current filter (for example "Spare has no matching equipment part 31", "Manual entry · Stock consistency 3"); pick one to see only that kind. Authorized managers tick items on the left of the table (on a phone, at the top left of each card) or click "Select all N matching the filter" (not just this page), then:
- "Mark handled" / "Reopen": after confirmation, changes them all at once.
- "Add note": the note is added after each existing note; nothing is overwritten.
- "Unlink with note": processes only selected items of the kinds "spare has no matching equipment part" and "applicable equipment includes disabled equipment" (same as for a single item); other kinds are skipped.

At the end it shows how many were processed and how many skipped (already in that state or not applicable). At most 5,000 at once.

Users with part-management permission can select "Run self-check" for current-workshop part information, equipment, task / project / worker links, and consistency between balances, reservations and movement records. System administrators also check roles / accounts, the database migration version, and existing backup / disk health information. The page shows the scope actually checked and when it finished. The check records findings and does not automatically change quantities, equipment ownership or source information.

For part information the check requires only the **name and model** (enough to find the part among existing parts). Code, manufacturer, main technical parameters and applicable equipment may stay empty and raise no finding; see what is missing under "Data to complete" in the parts catalog (above).

**Equipment parts and spares must match**: if an equipment part has the same “Model” and “Manufacturer” as a spare (ignoring case and spaces), they are the same item (if the part has no manufacturer, only the model counts; placeholders like “待确认” or “-” never match). In the parts list the “Spare” column shows the matching spare and the available quantity, and the spare details show “Used on equipment parts”. If only one side has a photo, that photo is used on both, so you do not upload it twice. The check reports:
- an equipment part with no matching spare, or with no model. For parts you do not keep in stock (e.g. a drum), tick “No spare needed” in “Edit part” and it is no longer reported.
- a spare with no matching equipment part (no part on active equipment has the same model and manufacturer).
- a spare still linked to equipment that has been deactivated (decommissioned).

For the last two, click “Unlink with note” in “Alerts” and enter a reason (default “The equipment has been decommissioned”): disabled and other-workshop equipment is removed from the applicable equipment, the reason is stored in “Reason there is no equipment part”, the alert closes and the check no longer reports it. Only this step stops the alert; to be reminded again, clear the reason when editing the spare.

Repeated checks reuse an existing finding. A self-check finding resolves when a later check confirms the correction. A finding you mark as "Resolved" stays closed while the problem is exactly the same. It reopens only if the problem changes (for example another field goes missing or a quantity difference changes) or returns after being fixed. For imported findings linked to an active part of this workshop, the check marks clearly recognizable old "资料待补" / "备件资料缺少" reminders as resolved, keeping the original text, raw data and notes; if the name or model is still missing, the check reminds you about that separately. Manual entries, equipment mapping, unlinked parts and unrecognized imported findings still need review. Manual and imported notes and their review status are retained. Global role / account, database and backup / disk findings are visible only to system administrators; current-workshop findings follow the viewing permissions.

**Upgrade compatibility:** technical information held in older notes using the compatibility format is placed into the new fields during upgrade, retaining its source. The drawer and edit form show only the user-written note; saving them preserves the internal source record. An upgrade does not convert installed equipment quantities into stock or overwrite receipt, issue or count records.

Stock changes need online confirmation. Offline values may be cached; saved input is not a successful issue. Reconnect, refresh availability and confirm.

## 11. Administrators

Open "Admin".

### 11.1 Worker roster
- **Click a cell to edit it**, as in a spreadsheet. Press Enter or click elsewhere to save.
- Use "Add row" to add a person. New people get **an account automatically**:
  - Roles with personal accounts sign in with the default password.
  - For management accounts, the username is the employee number.
- "Open accounts for people without one" creates accounts for everyone in the roster who still needs one.
- Use "Add column" to add custom columns, such as phone or certificate. You can rename or delete them.
- "Import Excel" / "Export Excel". Rows are matched by employee number. Check then confirm. People missing from the sheet are kept. Unrecognized headers become new columns.
- Buttons on each row:
  - "Photo": uploaded photos are cropped to a square automatically.
  - "Account": open an account, reset the password, disable or unlock it.
  - "Long-term schedule": set a personal cycle or change teams.
  - **"Delete"** (red and last): deletes only people **whose records have never been used**, such as test entries or mistakes, along with their accounts. If the person has tasks, attendance, overtime, sign-ins or audit records, the system tells you where the record was used. Turn off "Active" to keep their history.
- In the "Role" column, choose "Shift leader", "Deputy leader", "Team member" or a custom role.

### 11.2 Roles & permissions
The built-in "Other electricians" role starts with the current Member role's permissions and sign-in settings when upgrading, and can then be adjusted independently. Select this role for the relevant people in Workers, then edit and save its column in Roles & permissions. Existing people keep their roles, and changes to this new role do not change Member permissions.

- Each column is a role. Team leader, deputy leader and member are built in. You can add more. Choose the scope of each permission:
  - **"no"**.
  - **"own only"**: tasks the person leads or works on, and photos they uploaded.
  - **"own team"**: includes teams shown together that day.
  - **"own workshop"**: all teams in the person's workshop.
  - **"whole plant"**: all workshops. People with "View tasks" at this scope (for example, a plant manager) can switch workshops in the top bar.
- Also set the **sign-in method** ("Management account (username + password)" / "Personal account (photo + personal password)") and **"Show on its own on home page"**, which lists the role separately at the top of the shift's people list.
- Click "Save" in the column you changed. System administrators are unrestricted.
- The built-in "Workshop manager" role can manage everything in its workshop, including the roster and teams. See [12.3](#123-workshop-administrators).

### 11.3 Accounts
This page lists all sign-in accounts. Create **system administrator** accounts here. Open other accounts in the worker roster. You can reset passwords, unlock and disable accounts. Use "Relink" to link an account to the right person in the roster. For example, link an old team leader account such as t1_leader1 to the actual team leader. The username, password and history stay the same. If the account automatically opened when that person became a team leader has never been used to sign in, it is automatically deleted. Then delete or disable the old roster entry (the person with the same name as the account). You can **delete** administrator accounts that have never signed in. Accounts linked to roster entries are deleted together with the person in the roster.

### 11.4 Settings
- **"System name".** Shown in the top bar, on the sign-in page, in the browser tab and as the name of the app installed on the desktop or the phone home screen. When the name is MICA, the browser tab and the desktop app window title show the full name and slogan in the interface language. The browser usually updates an installed app (new name and icon) by itself within a few days, sometimes after asking you to confirm; if it doesn't, uninstall it and install it again. Enter it in any language and the system translates it automatically.
- **"Alert settings".** Set "Open longer than (hours)" and "Still open after N handovers".
- **"Default password for new workers"** (at least 6 characters). Change `123456` before going live. "Show the default password on the sign-in page" helps new workers sign in for the first time. Anyone on the factory network can see it. Turn it off once everyone has changed their password.
- **"AI API".** Set "Base URL", "API key" (only the last 4 characters are shown) and "Translation model". Use "Test connection".
- **"Access address (server IP)".** If the server IP changes, update it here. After you click "Save and apply", wait about 10 seconds and open the new address. Phones can keep the same certificate. If you have yet to change the computer's IP, enter both addresses first: "old address, new address". If the IP has changed and the old address no longer opens, use `http://127.0.0.1:8000` on the server computer to edit it. See deployment guide 9.4.
- **"Storage & backup".**
  - "Backup folder" (another disk is recommended).
  - **"Second copy (optional)".** Use a USB drive, a local network share or the sync folder of a cloud drive such as OneDrive, Nutstore or Baidu Netdisk. The cloud client uploads it automatically.
  - Check the last backup result or use "Back up now".
  - **"Restore from backup".** Choose a backup by time and click "Restore…". Enter your administrator password and "RESTORE" to confirm. The system pauses for a few minutes, then reloads automatically. Restoring **replaces the whole current database and all photos** with the backup. Entries made after that backup are lost. The system **automatically backs up the current data before restoring**. If you chose the wrong backup, restore that new copy to get back to where you were. Restore works for the entire system at a point in time. You cannot restore individual entries. It only works on a Windows server. If the system will not open, run `restore.ps1` on the server (see deployment guide 10.3).
  - **"Server alert language".** Choose Chinese, Serbian or English for watchdog pop-ups and event logs on the server. This is for whoever looks after the server and is independent of the page language.
  - **"Archive original photos".** Original photos older than N months are moved to another disk automatically. They still display in the system.

  The system backs up automatically every day at 03:40. Check once a week that the latest backup succeeded.

- **Alerts.** Administrators see a **red warning at the top of the home page** if a backup fails, there has been no successful backup for more than a day, or the disk has less than 5 GB or 10% free. If the service stops, the page will not open. The server watchdog checks every 5 minutes, restarts a stopped service automatically and shows a pop-up on the server computer (see deployment guide 9.5).

### 11.5 Glossary
The glossary lists technical terms such as ball mill, flotation machine and conveyor in all three languages. Translations use the terms in this list. You can add, edit or delete entries, and use "Import CSV" / "Export CSV" so Serbian colleagues can check them. Use "Retry failed" for tasks whose translations failed.

### 11.6 Audit log
Every change, sign-in, handover and export is recorded here as "who did what to which item: old → new". Filter by account, type or date. Records cannot be edited or deleted.

### 11.7 Export to Excel
In the task list or Attendance, click "Export to Excel". Choose "Period", "Team", "Worker" and "Sheet language". The export includes three sheets:
- Task details.
- Workload by person (hours and overtime).
- Attendance.

When several people take part in a task, each gets the time they took part: the whole stage by default, or only their own periods if set (see “Time per person” under hand-over).

## 12. Multiple workshops (plant-wide use)

The whole factory uses one system. Each workshop (for example, electrical, mineral processing or mechanical repair) uses it like its own system. Workshops can hand over tasks and lend staff to one another.

### 12.1 Workshops (system administrators)
Open "Settings" → "Workshops". Add a workshop (enter its name in one language and the system translates it), rename, disable or delete it.
- With one workshop, workshop names and controls stay hidden, just as before. After you add a second workshop, the entry page becomes "Plant overview".
- Existing teams, workers and equipment stay in the original workshop. After an upgrade it is called "Default workshop". Rename it to its actual name.
- Disabled workshops are hidden from the overview. Only empty workshops can be deleted (no teams, workers, equipment and so on).

### 12.2 Add teams and workers to a new workshop
1. Click the workshop name in the top bar and switch to the new workshop. System administrators can switch. "Plant overview" is also in this menu.
2. Add that workshop's teams under "Schedule" → "Teams" (for example, four rotating main teams and a day team). Each workshop has its own main teams, handover order and schedule checks.
3. Add people under "Admin" → "Workers". New people belong to the current workshop. Set the person in charge to "Workshop manager".

### 12.3 Workshop administrators
The built-in "Workshop manager" role has all permissions set to "own workshop". It uses a management account.
- Within the workshop, the role can manage all tasks, handovers, attendance, shift changes, overtime, projects, inspections, equipment and exports. It also has access to **"Workers"** (add people, edit details, change teams, set roles, open accounts, set personal schedules, import and export) and **"Teams"**. When creating a task, the administrator can choose a team and assign anyone in the workshop.
- The role cannot manage other workshops or assign roles with "whole plant" access. Workshop management, roles and permissions, accounts, glossary, settings and the audit log are for system administrators.
- Only system administrators can add or remove custom columns in the roster.

### 12.4 Work between workshops
- **Hand over to another workshop.** Choose a team under "Other workshops" during handover. The receiving workshop sees the task under "Received from previous shift" on the home page. The card shows its origin, for example "← Electrical workshop · Team 3". After handover, team leaders in the original workshop cannot see the new task unless they take part in it.
- **Borrow staff.** In Attendance, use "Batch assign" to assign people from another workshop to cover a team in yours. They appear among your workshop's people on duty and can be assigned tasks. Hours are credited to the people who worked them.
- **Move someone to another workshop.** Change their team in the worker roster to a team in the other workshop. System administrators and anyone who can manage both workshops can do this. Earlier attendance stays the same.

### 12.5 View the whole plant
- System administrators and roles with "View tasks" set to "whole plant" can switch workshops in the top bar. They can see each workshop's home page, handover, attendance and schedule. You can add a role like "Plant manager" in "Roles & permissions".
- Other people can see only their own workshop.

## 13. When there is no network

The system works in Wi-Fi dead spots if you have already opened it once while online.

| Action | What happens offline |
|---|---|
| Open the system and view tasks | Shows the data from the last time you were online. The top of the page shows "Offline: showing data from MM-DD HH:mm; new tasks and photos upload when back online". |
| Open task details | Unfinished tasks on the home page and task list were saved while online and can be opened. |
| Create a task (with photos) | Saved on the phone. |
| Start or finish a task | Saved on the phone with the time you tapped. |
| Add photos to a task | Saved on the phone. |
| Write a shift log | Saved on the phone. The shift is based on when you wrote it. |
| Hand over, discard, change attendance and similar actions | Needs a network connection. |

- On a weak connection, entries are saved to the phone first. Saving waits up to about 4 seconds for the server, then you can carry on while sending continues in the background. If the server rejects an entry, the reason appears in red under "Pending sync".
- For one minute after a failed load, available cached data appears immediately while the app tries to reach the server in the background. When the connection returns, data refreshes and open forms keep your input.
- Items stored on the phone count toward the number at the top right under "Pending sync". Task cards show "⏳ pending".
- **Uploads run automatically when you reconnect.** You can also tap "Pending sync" → "Sync now".
- If someone else changed the same task's status while you were offline, their change stays in place and the system tells you.
- Signing out clears the cached pages on your phone. **Items waiting to upload stay on the phone** and resume uploading when **the same person signs in again**. On a shared phone, wait for the "Pending sync" count to reach zero before using "Switch person".
- When you choose "Switch person" or sign out with items still unsent, the system first tries to send them (waits a few seconds). If that fails it says "You still have N unsent records": choose "Cancel" to wait for the network, or "Logout anyway". The automatic sign-out after 30 minutes also tries to send first.
- On the sign-in page, a person who has unsent items on this phone gets an orange number at the top left of their picture. If you see it on yours, sign in and they are sent automatically.

## 14. Frequently asked questions

**Can't find someone when creating a task?**
You can choose anyone on duty on this shift from any team, including people on a lunch break. If they are off, on leave or on another shift, arrange for them to work this shift in "Attendance" first. Set "Present", select "Actual shift" and choose your team under "Covering team". Then create the task.

**Translation still shows "Translating…"?**
It usually takes a few seconds. If the server cannot reach the internet or the AI API has a problem, the original is saved first and the system retries every 2 minutes. If it keeps happening, ask an administrator to check "Settings" → "AI API".

**Can't tap "Edit" on a task?**
Only administrators can edit completed tasks. Handed-over or discarded tasks cannot be edited. Members can only start or finish tasks they take part in.

**Does the home page show the wrong team?**
Check that day's entry in "Schedule" → "Shift calendar" for a shift change or holiday setting. Administrators should check the cycle and "First day of cycle" under "Teams".

**Does someone who works in separate morning and afternoon periods appear on both shifts?**
The shift with the most overlap applies (7–12 and 14–17 count as Day). Attendance and handover are recorded on Day. During the break, the system shows "On break" and the return time. They do not count as on duty during the break, but you can assign tasks to them. They still work from 15–17, so they also appear in the preview for the next shift (Middle) with "until 17:00" and count as on duty there.

**Someone from a team without a fixed schedule was assigned today but doesn't show on the home page?**
After you assign a shift in "Attendance" or set a personal cycle, that team normally counts as working the shift. It appears with the other teams on the shift, and the calendar shows "by members". If the team has a "Team shift change" that day, that change takes priority and the team does not count as on shift. The person still works, appears with the main team on that shift and can be assigned tasks.

**Does your phone say the connection is not secure, or does "Personal account" say it cannot reach the server?**
Install the root certificate once using the instructions at `http://server/install` (on an iPhone this is required, and it must also be switched on under Settings → General → About → Certificate Trust Settings). Then tap "Retry" on the sign-in page.

**Forgot your password or got locked out?**
Ask your team leader (for a member's personal password) or an administrator to reset or unlock it.
