# Work Log · User manual
[中文](USER_MANUAL.md) · [Srpski](USER_MANUAL.sr.md) · [English](USER_MANUAL.en.md)

> For people who use the system in the workshop: members, team leaders, deputy leaders and administrators.
> For installation, updates, backup and recovery, see the deployment guide: [中文](../deploy/windows/README.md) · [Srpski](../deploy/windows/README.sr.md) · [English](../deploy/windows/README.en.md).
> For developers (and AI), see [AI_GUIDE.md](AI_GUIDE.md).

**Swaps and offline sending**　After work, a handover to your team goes to its first upcoming shift. Arrange cover or correct attendance for leave, sickness or absence. Both teams must be active throughout a swap. Drafts use the original workshop. For an older automatic booking with no workshop, switch to the original workshop and confirm in the outbox. Unavailable workshops leave drafts pending.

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
- **On Android, install the app** (from version 1.0.4 its icon and name are MICA). Open `http://server/app.apk` in your browser, download it and install it. When you first open the app, it scans the factory Wi-Fi for servers. Tap a server to connect. If the scan finds nothing, enter the address you use on the computer under "Or enter the address manually" and tap "Connect". **You do not need to install a certificate.** From version 1.0.5 the app can download files (PDF, Excel and so on): they are saved on the phone in “Downloads / MICA”, and you can then tap “Open”. On an older version, tap “Check for updates” first. System updates do not require reinstalling the app. When a new app version is available, tap "Update" in the prompt. The app downloads it. Tap "Install" in the installer. The first time, follow the prompt to allow "Install unknown apps". If you tap "Later", the app stops prompting you about that version. You can use "Check for updates" in the menu at any time. If the server address changes, open the menu → "Server address (app)". Your phone's Back button first closes any open full-size photo, task details, project details or pop-up. With nothing open, it goes back a page. At the first page you see "Press back again to exit". Press Back again within 2 seconds to return to the home screen. On a full-size photo, spread two fingers to zoom in, pinch to zoom out and drag with one finger. There are also buttons below to zoom in, zoom out and rotate. Excel exports do not download in the app. Use a computer to export.
- **First use in a browser (iPhone or computer).** Follow your administrator's instructions to install the root certificate once. Open `http://server/install` for illustrated instructions in Chinese, Serbian and English. After that, the browser stops showing "Not secure".
- **Add to your home screen.**
  - Android Chrome: menu → "Add to home screen".
  - iPhone Safari: Share button → "Add to home screen".
  - Once installed, open it from your home screen like any other app.
- **Switch languages.** Choose 中文 / Srpski / English in the top right. On a phone, open "More".
- **Day / night mode.** Click the sun or moon icon at the top right (on a phone, "More" → "Switch to night mode"). Your choice is remembered on this device. Until you choose, dashboards are dark and work pages are light.
- When a new version is available, a notice appears in the top right. Tap "Reload". The page waits for you to reload so you can finish what you are entering.

## 3. Sign in

**If the factory has more than one workshop**, the address opens the sign-in page of the first workshop (EMM workshop) directly; the workshop name is shown above the form. Team accounts of other workshops tap “Switch workshop” and pick theirs in “Plant overview”; the phone remembers it. People who sign in with a username or worker number choose nothing and land in their own workshop.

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

On a computer, use the top navigation bar. The top bar order is Home, Tasks, Projects, Equipment, Spare parts…, with People & schedule at the end (you only see what you have permission for). On a phone, the bottom tabs are "Home" / "Tasks" / "Projects" / "Equipment". The other pages (spare parts, people & schedule…) are in "More".

| Page | What it shows | Who can see it |
|---|---|---|
| "Home" | Overdue warnings, current and next shifts, who's on shift and handover | Everyone |
| "Tasks" | Task list, search, filters and task creation | Everyone (members only see their team's tasks and tasks they take part in) |
| "People & schedule" | Three tabs: **"Attendance"** (who works which shift each day, leave, cover, overtime), **"Schedule"** ("Team shift change"; "Teams", "Shift times" and holidays are under "Settings" on the right) and **"Workers"** | Everyone can view "Attendance" and "Schedule" (permissions determine what you can change); "Workers" needs a roster permission (team leaders reset members' passwords there) |
| "Projects" | "Projects" / "Scheduled inspections" / "Shutdown planning" | Everyone |
| "Equipment" | Equipment list and tasks for each piece of equipment | Everyone |
| "Spare parts" | Parts catalog, pending material, stock records, issues and Excel | Users with spare viewing permission, in the current workshop |
| "Topology" (drop-down) | "Network topology": network devices, connections and fibre routes of the whole plant; "Camera topology": cameras, switches, IPs and photos | Everyone can view; editing needs a separate permission |
| "MPP MES" | Process diagrams, live values, trends and alarms (view only, see 10.5) | Users with MPP MES permission |
| "Admin" (drop-down) | "Roles and permissions", "Training & exams", "Menu settings"…; at the bottom, "System (whole company)" links to "Settings", "Accounts & permissions", "Glossary", "Audit log" and "Feedback" | System administrators (a team group admin sees only what they may use, without "System") |

> With multiple workshops, the current workshop appears beside the system name in the top bar. Home, handover, tasks, attendance, schedule, projects, inspections and equipment show only the current workshop (see section 12).

> "Roles & permissions" determines what each person can do (see [11.2](#112-roles--permissions)). The descriptions below use the default settings.

### 4.1 How the interface works
- For a problem or suggestion, click the "Feedback" icon at the top right (also under "More" on a phone), see [5.7](#57-feedback).
- The "Actions" column is on the far right of tables. On a computer, all buttons fit in one row. On a phone, the one or two most common buttons are visible. Tap "⋯" for the rest. The red "Delete" button always comes last.
- On phones, buttons at the top of the page have the same width and appear two to a row.
- **On a computer you can work from the keyboard** (for help, click the keyboard icon at the top right, next to "Feedback"):
  - **Arrow keys**: move through lists and tables (tasks, projects, attendance, schedule, workers), and left or right between buttons. When a page has just opened, ↓ goes straight into the list.
  - **Enter**: open the selected item or press the selected button. In a field of a small window it saves.
  - **Ctrl + Enter**: save a large form (such as a new task) or add a shift log entry. In a multi-line field, Enter alone starts a new line.
  - **Esc** closes the window, **Tab** goes to the next field, **Space** ticks a box. In single-choice options, arrows only move and Space or Enter selects; type numbers directly, arrows do not change them.
  - **MPP MES (WinCC) diagrams**: arrows move between devices, Enter shows details, Enter again shows the trend, Esc goes back one step. Page Up / Page Down changes the diagram, + − 0 zooms, / finds a device. For the full list, click the keyboard icon at the top right of that page.
  - For deleting, finishing a task and spare part stock changes, "Cancel" is selected first. Press → to reach the confirm button, then Enter. This prevents accidents.
- On a phone, the shift calendar uses one character per shift (in Chinese: 白 / 中 / 夜 / 休; in Serbian: 1 / 2 / 3 / /, as on the factory attendance sheet). Press and hold to see the full name.

## 5. Members: everyday use

By default, members can see their team's tasks, **start and finish tasks they take part in**, and **take photos** for those tasks.

### 5.1 Find your tasks
- The bottom half of "Home" shows "Handover": "Received from previous shift", "Team to-do", "Done this shift" and "Done in previous shift" – the same four lists for every team. Around the shift change, while the previous shift still has project work to hand over, an extra list "To take over" appears at the top (see chapter 7).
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

**Repair card**: about 5 minutes after a task with an equipment fault is done, AI drafts a card from the task text and logs: symptom, cause, action, outcome. **You do not click anything.** The clearer the log, the better the card.
1. Home shows “Repair cards waiting for you to confirm”. Click **“Confirm”**. Only people who may confirm see it (at first the team leader and deputy for their team, the workshop administrator for the workshop). You can also confirm in the task details.
2. Check the text. **“Based on”** shows which log each field comes from. A cause that is not stated stays blank.
3. If it is right, click **“Confirm”**; if not, **“Edit”** and then confirm; if it is no use, **“Not needed”**.
4. Confirmed cards appear in the details of other tasks for the same equipment, under **“Earlier repairs of this equipment”**. Click a line to open it.
5. If the task was reopened, confirm the card again. For an old task without a card, click **“Draft for …”**.

### 5.5 Can't read the other languages?
The large text on each task is in your current interface language. The smaller text below is in the other two. "Original" shows what the person entered.

### 5.6 Take an exam
1. When you have an exam, a notice appears at the top of Home; tap "Go to exam". You can also use "Training & exams" (under "More" on a phone). Log in with your own account.
2. The clock starts when you tap "Start exam" and **does not stop if you leave or turn off the phone**. It changes colour when 5 minutes remain.
3. Tap an option to answer. Where it says "more than one may be correct" you can choose several. For fill-in questions, type the answer. Change the language at the top right; tap a picture to enlarge it.
4. Every answer is saved right away. Questions are ordered: single choice, true/false, multiple choice, fill in. Within a type, the order may differ per person.
   - **Phone**: swipe left or right to change question, or use "Previous" and "Next". The question numbers are at the top; slide the strip and tap a number to go there.
   - **Computer**: after a single choice or true/false answer the next question opens by itself; the numbers are on the right. In fill-in questions Enter goes to the next blank. You can also use the keyboard: ↑ ↓ to move, Space to choose, ← → to change question.
   - You can turn "Go to the next question after answering" on or off; on a phone it starts off.
   - A coloured number is answered, half coloured means a fill-in is incomplete. If unsure, tap "For later" and the number gets an orange dot.
5. Without a network you can continue; answers stay on the device and are sent when the connection returns. **You must be connected before time runs out**; answers that have not been sent do not count.
6. Tap "Submit". It lists the numbers of questions not answered, incomplete or marked for later; tap a number to go back. After you confirm, nothing can be changed. When time runs out, the exam is submitted automatically.

If the phone breaks, log in on another one and tap "Continue exam"; the first one can then no longer be used to answer.

**Results**: your score is shown right after you submit. "Awaiting review" means a person still has to mark a fill-in answer. In "Training & exams" tap "See result" for scores by category and the comment; **mistakes are shown only after the exam ends for everyone**. Whether correct answers and explanations are shown too is decided by whoever set the exam.

### 5.7 Feedback
1. Click the "Feedback" icon at the top right, choose "Problem" or "Suggestion", write a few sentences, add up to 5 pictures if useful, and click "Send". Write in your own language; it is translated automatically.
2. The current page, your name and the time are added for you. It is best to send it from the page where the problem is.
3. Follow the status and reply in the same window under "My feedback".
4. You cannot send without a network. Your text stays in the window; do not refresh the page or log out, and click "Send" when you are back online.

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
- **"Equipment"** (optional, one or more) links the task to equipment, for example several machines checked on one inspection round. A **"Check result"** block then appears, one box per piece of equipment:
  - Click "OK", "Problem fixed" or "Problem not fixed"; click the same button again to clear it. With several pieces of equipment, click "✓ All OK" (everything not yet filled becomes OK), then change the one with a problem.
  - For equipment with a problem (and for breakdown repair and planned maintenance tasks) you can choose that equipment's "Part"; for equipment with a problem and for breakdown repairs also the "Fault category".
  - You can leave it empty and fill it in later in the task details (see below).
  - If the workshop has a "Default fault category" (for example "Electrical" for the electrical workshop), it is preselected when you mark a problem or add equipment to a breakdown repair task; change it if it is wrong.
- **"Lead" and "Workers".** You can choose anyone on duty in this workshop on this shift, from any team. That includes people "On break" at lunch and people whose hours overlap this shift (for example, members of the day team working 06:00-18:00 can be selected on Middle from 15:00-18:00). For anyone on leave, off or on another shift, arrange for them to work this shift in "Attendance" first. System and workshop administrators can select anyone within their scope.
- **Suggest people.** Below “Workers”, click “Suggest people ▾”. It lists the people you can assign in this shift, ranked by the last year of records: how often they worked on this equipment / part, average hours, similar jobs, same task type, and whether they are “Busy / Assigned / Free” now. Click a name to add the person (they become the lead if there is none). It is only a suggestion based on the records in the system; more records make it more accurate.
- **Who can create tasks.** The main team's leader and anyone working this shift whose role allows "Create tasks".
- **"Status".** You can create a task as "In progress" or "Done" to record work that has already happened.
- Fill in "Start", "Finish", "Open issues" and "Photos" as needed. "Finish" cannot be later than now.
- **"Shift of the task".** The form shows the date and shift the task will be recorded in. Check it before saving.
  - With **"Automatic"** in "Team" (the default; the suggested team is shown next to it), your attendance on that day decides:
    - You are working now: the current shift. If your team does not work this shift (for example, a day team member working 06:00-18:00 at 16:00, during Middle), it goes to the main team's handover on Middle.
    - You came in early and your own shift has not started yet (for example, you start at 06:30 and enter the task at the 06:45 meeting): your own shift (Day).
    - You are covering for another team today: the team you cover for, also within 2 hours after that shift.
    - Within 2 hours of finishing your shift: the shift that just ended. After that: your team's next shift.
  - **If you choose a team, the task goes to that team.** Only system and workshop administrators have the team list; for everyone else it is automatic.
  - When that team is not working now, choose **"late entry"** (the shift that just ended, up to 12 hours back) or **"next"**; both show the date. For example, at 17:30 choose "late entry" to record work from today's Day shift.
  - If the status is "In progress" or "Done" but the shift has not started yet, a yellow note asks you to check the shift.
  - If saving says the shift can no longer be chosen, the shift changed while the form was open. Check the new shift and save again.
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

- **Tasks that cannot be handed over.** Turn off "Can be handed over" when you create or edit a task to keep it with your team. It has no "Hand over" button. On the home page handover, its checkbox is grey and cannot be ticked. The card shows "🔒 not transferable", and it is never handed over automatically. A project's sub-tasks follow its setting. If the task is still open in a later shift, the card shows your team's current shift (or its next one when off duty), and the task details also show the original shift. You assign people who are on that shift. When you press "Start" (or "Done" straight away), the task is recorded under the shift in which it was actually started, also in exports and statistics. If you press it after your shift, it goes to the last shift your team worked. The original shift stays in the change history.

### 6.5 Discard tasks
If a task no longer needs doing, use "Discard" under "More ▾" in the task details. **Enter a reason.** Once discarded, the task cannot be edited.

### 6.6 Other things team leaders can do
- Attendance: record leave, change shifts, batch assign and add overtime for their team (see section 8).
- Schedule: use "Team shift change" for their team or swap with another team (see section 9).
- Projects and scheduled inspections: create them for their team (see section 7).
- Equipment: add or edit equipment.
- Worker roster: **reset personal passwords** for members of their team who use personal accounts. If given the permission, they can also see their team's exam results.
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
   - **See it at the handover meeting.** From 15 minutes before the shift ends (06:45, 14:45, 22:45) the incoming team sees this work on the home page under "To take over". It is view only; the outgoing shift keeps working as usual.
   - **Start when the shift changes.** From 07:00, 15:00 or 23:00, open an item and choose "Take over and start". The work moves to your shift and its time starts counting; then choose the workers. This needs a network connection.
   - **Automatic handover.** If nobody takes it over, it is handed over automatically 30 minutes after the shift ends and appears under "Received from previous shift".
   - If the outgoing shift forgot to choose "Done", it can still do so until the work is taken over, but it can no longer choose "Start". After that the incoming shift decides.
   - Several items of the same project are shown as one row (📁 project name and progress); tap it to expand.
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

Once the time is confirmed, a workshop administrator or someone with the "Shutdown planning" permission opens "Projects" → "Shutdown planning" → "Add shutdown time" and enters the start and finish, including hours and minutes. Use factory local time. For example, 10 January at 08:30 to 11 January at 18:00. Work appears in the appropriate team's normal to-do list at 08:30 and becomes overdue only if unfinished when the end time is reached. Existing waiting work is linked automatically; either the work or the shutdown can be registered first, without creating duplicate tasks.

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
- **Swap two people's shifts.** Use "Swap this day's shift with" and "Swap" to swap on a specific day, including across teams or with someone who is off, but only within one workshop; to get help from another workshop, use "Batch assign".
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
| **Team** | Team cycle: "Schedule" → "Settings" → "Teams" | Change a whole team's shift or swap two teams: "Schedule" → "Team shift change" |
| **Person** | Move to another team or set a personal cycle: "Workers" → "Long-term schedule" | Leave, cover another team, change shift, batch assign or swap two people: "Attendance" |

**Priority:** person on a day > personal long-term schedule > team on a day > team long-term schedule. For example, if the day team is changed to Off, people on personal cycles still work their own schedules. If a person's attendance is edited, that record takes priority.

In "People & schedule" → "Schedule":

### 9.1 Shift calendar
See which shift each team works each day. Warnings for the month appear at the top, for example if a shift has no team or two main teams are on the same shift.

- Small text below a cell:
  - "was: Middle" means the shift was changed.
  - "7-12 14-17" means custom hours.
  - "by members" means the team itself is off but some members were assigned individually, so the team counts as working this shift. **If the team has a "Team shift change" that day, it takes priority.** If the team was set to Off, it stays off. People assigned individually still work and appear with the main team on the shift.
- Tap a cell to open "Team shift change" if you have permission. Expand "Why?" at the top of the pop-up. If you cannot change shifts, tapping the cell opens the explanation directly (see 9.6).

### 9.2 Team shift changes (temporary)
- **Move the whole team to a different shift on selected days.** Choose Day / Middle / Night / Off or "⏱ Custom hours" (for example, 07:00–12:00, 14:00–17:00).
  - Working hours are entered the same way everywhere (attendance, team shift change, shift cycle), to the minute. On a computer, pick a full or half hour from the list, or type `0715` or `7:15`. On a phone, use its own time picker. A red box means the time was not recognised: correct it before saving.
  - Use "Save as template" for hours you need often, then choose them under "My hours templates". To change a template, select it, edit the hours, save it again under the same name and confirm. Only you can see your templates. Changing one does not affect shifts already set.
- **Swap two teams** for selected days. Swap again to switch them back.
- Use "Back to schedule" to undo a change.
- Choose “Preview change” to compare teams, staffing, cross-workshop cover and visible automatic bookings. Open “Individual exceptions and reasons” for personal cycles and attendance. Notices distinguish new, existing and resolved issues. A lower count is a warning, with no fixed minimum.
- Check full dates, shift date and handover for custom hours. For April 1, 22:00–06:00 starts on March 31. Choose “Back to edit” or “Confirm and save”. Preview again if the data changed.
- Team leaders can change their own team. For a swap, one of the two teams must be their own.

### 9.3 Teams (administrators)
Open "Settings" → "Teams" on the right of "Schedule". "← Back to schedule" returns to the calendar.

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
These are also under "Settings" in "Schedule".

- "Shift times" sets the starting times for the three shifts (default 07:00 / 15:00 / 23:00). Night runs from the previous day's "Night shift starts" to the current day's "Day shift starts".
- "Holidays / make-up workdays (day team)" applies to teams that take holidays off, such as the day team.

### 9.6 Why? (How a shift was worked out)
Access to "Why?" comes from **"See why a shift is scheduled (“Why?”)"** under "Admin" → "Accounts & permissions" → "Roles & permissions". Choose "own team" / "own workshop" / "whole plant" / "no". By default, team leaders, deputy leaders and workshop administrators have workshop access. Members do not have access.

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
- When you create or edit a task, you can select equipment (more than one if needed). The task card shows the first piece of equipment as "⚙ Code Name", followed by a count such as "+2" when there are more; task details list all of them. A task counts for every piece of equipment it is linked to.
- Under “Actions”, open **“Components” → “Add part”**. Enter a name in one language. The system translates empty fields after saving. You can also enter a “Model” (saved as typed, not translated), a “Manufacturer” (used with the model to find the matching spare, see “Spare parts → Alerts”), tick “No spare needed” and add one “Photo” (on a phone you can take it directly); click the small photo in the table to enlarge it, and the model is also shown when you pick a part in a task. Use “Edit part” to edit the names, model and photo and clear any fields you want translated again. Use “Move up” and “Move down” under “⋯”. Use “Deactivate” for a part linked to a task and “Delete” for an unused part.
- **Documents (drawings, manuals).** Under “Actions”, click **“Documents”**. Everyone can preview them on screen; downloading the original needs “Download original documents” (system administrators only by default). Without it there is no “Download” button, and files that cannot be previewed, such as Word and Excel, cannot be opened. Uploading needs the role permission “Upload equipment documents” and deleting needs “Delete equipment documents” (the administrator assigns them under “Admin → Accounts & permissions → Roles & permissions”). Choose the type (Manual / Drawing / Other), optionally a title, then “Upload” and pick the file (PDF, Word, Excel, text, image, DWG / DXF, ZIP, max 200 MB). The system reads the text from PDF, Word and text files (“Searchable”); images and scanned PDFs are only stored (“Not searchable”).
- **WinCC points.** Under “Actions”, click **“WinCC points”** to link WinCC points to this equipment. You need the role permission “WinCC points: link to equipment” and permission to edit equipment; at first only the system administrator has it.
  1. Tick points under “All points”. “suggested” means the tag or name contains the equipment code; you can click “Tick all suggestions”. **A suggestion can be wrong, so check each one.**
  2. Under “Selected”, choose the use of each point (Running signal / Fault signal / Other) and a part (optional). Running signal: 1 = running, fault signal: 1 = fault; on/off points only.
  3. Click “Save”. One point can be linked to several pieces of equipment. Equipment with linked points cannot be deleted until you remove them here.
- **Fault snapshot**: when equipment with linked WinCC points has a fault, the system saves the curves before and after the fault within a few minutes; nothing has to be filled in. Open it in the task details under “Fault snapshot”, or on the timeline of that equipment in the equipment statistics. You need the role permission “Fault snapshots: view” and access to that task; at first only the system administrator has it.
  1. Each point has its own curve. **The red line is the fault time**, and a break in the line means no data. Point at a curve (touch it on a phone) to see the value at that moment (over longer periods it is the average, with the minimum and maximum in brackets); on a computer the ← → keys also work.
  2. Above the curves choose “± 10 min”, “Per second, all”, “± 1 day” or “7 days before – 1 day after”.
  3. The fault time is estimated by the program and can be wrong. People with permission click **“Change time”** and enter the real time; the data is then captured again. **Per-second data is kept for only a few days, so change it soon.**
  4. If new points were linked later, or the collector sent missing data afterwards, click **“Capture again”**. What is already saved is not lost.
  **Searching documents**: in the “Documents” window type a keyword, model or tag and click “Search” or press Enter. Titles, file names, the text inside and drawing translations (PDF, DXF, DWG) are searched; separate words with spaces (all must be on the same page). Results show the page number and the passage; click one to open the PDF at that page with the words marked in yellow. An open PDF also has a search box, and “↑” / “↓” go to the previous / next page with a match. Matches in a translation are labelled “English” or “Srpski”; click one to open that translation. The search box in an open PDF searches the language you are viewing. A language the drawing has not been translated into cannot be searched; documents marked “Not searchable” (images, scans) are found by title and file name only.

  **Searching CAD drawings**: clicking a DXF / DWG result zooms to that place and marks it with a yellow frame; “↑” / “↓” go to the previous / next match. If it says “Text not read yet, open the preview once”, the text is read automatically when the “Documents” window is opened on a computer (up to 10 MB); for larger files open “Preview” once.
  “Preview” opens PDFs, images and CAD drawings (DXF / DWG) right in the browser. **Computer**: zoom with the mouse wheel, hold the button and drag to move. **Phone**: zoom with two fingers, move with one. The + and − buttons work too. “Full screen” fills the screen; return with “Exit full screen” or the back key.
  PDF: pages run one below the other; swipe up and down on the phone or use the mouse wheel on the computer. For a PDF with several pages, hold Ctrl and turn the wheel to zoom (a single-page drawing zooms with the wheel alone). You can also use the arrows or enter a page number, and click the percentage to fit the page width. CAD drawings: “Fit to window” shows the whole drawing, “Layers” hides layers you do not need, and the drop-down switches between the model and layouts. CAD drawings are view-only; fonts and line widths may differ slightly from CAD software and the original file prevails. If a drawing is larger than 60 MB or cannot be opened, download it and use CAD software, or save it as DXF / PDF and upload it again. With translation enabled, the system fills in missing Chinese, English and Serbian titles for new and existing documents in batches. File names and contents stay unchanged.
  **Drawing translation**: above a PDF or CAD drawing there are the buttons “Original / English / Srpski”. Choose a language and the Chinese text is replaced in place; the original file is not changed and you can switch back to “Original” at any time. The first time takes a while (a few minutes for drawings with a lot of text; you can close the preview), after that it opens at once for everyone. For PDFs of type “Drawing” the English version is made automatically a few minutes after upload.
  Nothing is translated twice: text that already has a translation next to it stays as it is. If a PDF has one page in Chinese and one in English, or they are two files on the same equipment, the system shows where that version is – click “Open”, or “Translate anyway” if it is the wrong one. For CAD files the names may differ only by the language mark, e.g. “Pump CN.dwg” and “Pump EN.dwg”.
  This is machine translation: **for wiring and parameters the original drawing prevails**. If tags or numbers do not match, the translation is not used and the Chinese text stays. Scans, photos, drawings whose text was turned into lines and PDFs over 500 pages cannot be translated. Hundreds of pages take long (the progress is shown above); you can close the window and come back later. PDFs over 60 pages are not translated automatically after upload; click a language to start. People with upload permission can add terms to the glossary and click “Translate again”.
- Choose **“Copy parts from another equipment”**, pick the source equipment and click “OK”. The system adds its active parts that are missing from this equipment (with their model and photo).
- **Many documents at once.** Click **“AI document import”** at the top of the page and choose files or a folder. The system suggests a title, type and equipment for each; nothing is saved until you check and confirm. This needs both “AI equipment document import” and “Upload equipment documents”.
- On a phone each piece of equipment is a card with its buttons underneath; export and import are under “Excel ▾” if you have both permissions; with only one you see just that button.
- **"Check result"** in the task details lists every piece of equipment of the task. Anyone who can start / complete or edit the task can click "OK", "Problem fixed" or "Problem not fixed" there and choose "Part" and "Fault category"; it is saved at once (needs a connection to the server). The task card shows "⚠ N problem(s) not fixed".
- **"AI guess"** next to a part or category means the system guessed it from the work text (separately for each piece of equipment). Once you change it, your choice is kept and not overwritten; on handover each piece of equipment's result moves to the next segment.
- Click the **task count** to see that equipment's tasks (open / all).
- **"Export Excel"** (needs "Export equipment list and statistics to Excel", system administrators only by default). Each language has its own column so Serbian colleagues can check the entries.
- **"Import Excel".** Rows are matched by equipment code. Existing codes are updated and new codes are added. Check the file, then confirm. One bad row blocks the whole import.
  - Headers can be in Chinese, Serbian or English.
  - To specify a language, use a header such as "Name sr". A column with no language uses the current interface language.
  - In the Excel “Parts” column, separate names with `,`, `，` or `、`. Export lists active parts. Import matches names in the column’s language, adds missing parts and keeps existing ones.
- Equipment linked to tasks cannot be deleted. If it is no longer used, untick "Active (untick = inactive, can no longer be chosen in tasks)". It will no longer be available when creating tasks.

Administrators, team leaders and deputy leaders can manage equipment by default. Everyone can view it.

### 10.1 Equipment statistics
Next to the "Equipment" page title, switch to **"Statistics"**. Administrators, workshop administrators, team leaders and deputy leaders can view it.
- Choose a period. The default is the last 90 days. Use "Last 30 days", "Last 90 days" or "Last 365 days".
- The four counts at the top are "Breakdowns", "Equipment with recurring breakdowns", "Open" and "Equipment without tasks" for the selected period. A task linked to several pieces of equipment counts once for each of them in the table, but only once in "Breakdowns" and "Open" at the top.
- **Faults are counted per piece of equipment**: equipment in a breakdown repair task (unless it is marked "OK") and equipment where an inspection or other job found a problem ("Problem fixed" or "Problem not fixed") each count once. If an inspection checks 8 machines and only one has a problem, only that one gets a fault.
- **"Most breakdowns"** shows the top 10. Longer bars mean more breakdowns. Pay attention to equipment marked "⚠ Recurring". It had 3 or more breakdowns within 30 days.
- **"All equipment".** For each piece of equipment, see "Faults on device", "Problems not fixed", the counts of breakdown repairs, planned maintenance, inspections and other tasks, open tasks (and overdue tasks), average time to fix (from entry to completion), work hours, handovers, shift log entries and the last task. Click a column heading to sort.
- **Click any piece of equipment** to see its jobs in time order. Each shows type, status, the check result, part and fault category of this equipment, which shifts handled it, time to fix and each shift's logs (what they changed or found). Click the number to open the task.
- “Breakdown by part” shows “Breakdowns”, “Planned maintenance”, “Total”, “Open” and “Recurring”. A part is flagged at 3 or more breakdowns within 30 days. Tasks without a part appear under “Unclassified”. “Fault category” lists the breakdown count in each category.
- A job counts once even if it was handed over several times. The last segment supplies the check result, part and fault category.
- **“Export Excel”** (same export permission) uses the current interface language. The “Task chains” sheet includes “Parts”, “Fault category” and “Check result” columns (for this equipment).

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

A supplied spare code takes priority within the current workshop. Without a code, a unique active match by manufacturer and part number, then by name, model and manufacturer, fills empty fields and preserves minimum stock. No candidates means a new code. For uncertain matches, choose an existing spare or confirm a separate one and preview again. Inactive candidates cannot be selected. If more than 50 matches exist, specify the verified code in Excel.

Compatible rows for one spare combine equipment links. Resolve conflicting values in Excel. Append is the default. Replace removes unlisted links only when equipment is supplied. Check source rows and link changes before confirming. Preview again if related data changed. Catalog imports leave quantities and reservations unchanged.

**Protection against mistakes: check before saving, and undo**

- When you edit a spare or an equipment part and click "Save", the system first lists "old value → new value". Nothing is written until you click "Confirm and save"; "Back to editing" returns to the form. For equipment it names what is removed and what is added. If nothing changed, the window just closes.
- If you click "Cancel" or "×" or press Esc with unsaved input, the system asks first: "Keep editing" or "Close without saving".
- After saving, **"Undo this change"** appears at the bottom of the page. It stays while you are on that page, disappears when you leave or refresh, and covers only the latest change. It first shows what will be restored; then click "Confirm undo". Marking a part as needing no spare can be undone the same way. Only the person who made the change can undo it, and only until someone else changes it. Photos are not undone. Batch handling, unlinking with a note and merging have no undo.
- If two people change the same field at once, the second one sees "Not saved: someone else changed this record". Nobody's work is overwritten. Copy your input, close the window and open it again.

**Issues and manual self-check**

Open "Issues" to review "Needs review" findings, switch to "Resolved", or search problems, sources and notes. Each record retains the original problem, source file / worksheet / row and source data. Authorized managers can use "Add note" for a new finding, then "Notes and status" to record the result, link the relevant part or equipment and change its status. "Edit part" opens the actual catalog record so its parameters, manufacturer or equipment links can be corrected. Editing an issue note alone does not change the catalog or stock. Search covers the problem, source and note, plus the code, name and model of the spare and the code and name of the equipment (in all three languages); with a search or filter "N found" is also shown.

**What is wrong**: click “▸ What is wrong” under any finding. It shows which spare or equipment part it is about, the model and manufacturer entered now, and where they differ. Similar models are listed with the differing characters in red, next to “Edit spare” and “Edit equipment part”; possible duplicates are compared side by side. In the edit window the field to correct is red and has a suggestion; it is filled in only when you click it and takes effect only when you save. Once the field is right, the red mark disappears at once. After saving, the system rechecks just this finding and resolves it if the problem is gone. If the applicable equipment includes deactivated machines, remove them with the button offered, then save. Similar models are only a hint: check the actual item before changing anything. The source data is at the bottom under “View original data”.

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

### 10.3 Network topology
On a computer: hover over "Topology" and choose "Network topology". On a phone: "More" → "Network topology". There is one register for the whole plant. The language follows the system; remarks stay in the original language.

- **"Site map"**: fibre cables between areas and to other places. Click an area for details, double-click to open its diagram.
- **"Area diagram"**: "Topology" shows where a line goes; "Cabinet panels" shows every port by cabinet. Click a device for its connections, click a port for the whole line.
- **Changing connections on the diagram** (needs edit permission): in "Area diagram" click "Edit connections". Drag from one port to another to add a connection; click a line and drag the dot at one end to another port to move that end. Green frames show ports you can use. On a phone, tap the two ports one after the other. Clicking a port that already has a connection lists what you can move or delete.
  - Other end in another area: click the first port, switch to that area and click the second, or use "Choose from list…".
  - Check both ends in the dialog; nothing changes until you confirm. "Undo" takes it back; click "Save" at the end. New connections start as "To verify".
  - **The cable type is filled in automatically** from fibre / copper ports, same or different cabinet and area: patch cord, cable between cabinets, outdoor cable or network cable. You can choose another. If one end is fibre and the other copper, you must choose it yourself.
- **Connecting cables on the site map** (needs edit permission): click "Connect cables" and drag from one area to another (on a phone, tap the two areas). Choose the patch panel and first port at both ends and the number of cores, check every core and click "Connect". Ports that are full or already have a cable are not ticked.
  - Panel or port not known yet: leave it empty and only the route is recorded. Later click the line and choose "Connect ports".
  - To a place outside the register: click the area, then "Outside place…" and enter its name.
  - Moving: click the line and drag the dot at its end to another area, or use "Move … end" on the right. If several cables share a line you are asked which one. "Remove…" is on the right.
- **Search**: type a device name, IP, cable number or place and press Enter.
- **The tables (devices, connections, fibre routes, site checks)**: the diagrams are drawn from them. Click a cell to edit it; "Undo" takes it back.
- **"Renumber cables"** (for people who may edit): the button above the "Connections" table. A number is "workshop name-cable type-serial number", for example `Grinding-FOUT-001`: FOUT outdoor fibre cable, FCAB fibre cable between cabinets, FPAT fibre patch cord, ETH Ethernet cable, MISC other; the workshop is the area of the device at end A. Workshop names and type codes can be changed, and the old and new number of every cable are listed below. Check them, click "Apply", then "Save". The old number stays in the "Old no." column and can still be searched; labels on site have to be changed by hand. New connections get their number by the same rule; running it again only changes numbers that do not follow the rule. The codes are a plant convention; exported CAD drawings explain them in the legend.
- **"IP addresses"**: one row per address, filter by network; the "Check" column marks duplicate and invalid addresses. Click "Import IP table", pick your own Excel file (.xlsx, .xls, .csv), check where each column goes, click "Import", then "Save". Importing again only completes and updates the same addresses and deletes no other rows; password columns are never imported. "Pick up from device list" adds addresses written in device names; "Download empty template" gives an empty table.
- **"Save"**: others see your changes only after you save. Leaving without saving asks first and keeps a draft. If someone saved a newer version before you, nothing is overwritten; you are asked to reload.
- **"Version history"** (in the settings tab): what each save changed, and restoring an older version (click "Save" afterwards).
- **Export**: "Export xlsx" and "Download HTML" (offline copy) in the file menu; CAD drawings in Chinese, English, Serbian or bilingual on the area diagram.
- **First use**: someone with edit and import permission chooses "Import register HTML" in the file menu, picks the old file, confirms and clicks "Save".

Permissions are in "Roles & permissions": everyone has "Network topology: view"; "Network topology: edit" is for system administrators only by default. Exporting and importing files have their own permissions, "Both topologies: export" and "Both topologies: import files", also for system administrators only by default; importing needs the edit permission too.

### 10.4 Camera topology
"Topology" → "Camera topology" (on a phone under "More"). There is one for the whole plant. The language follows the system; camera names stay as they are.

- **Line colours**: blue is copper cable, gold is fiber, dashed red is to be verified. Until someone changes it, a link to a device in another area shows as fiber and a link within the same area as copper. To change it, click the device and choose under “Cable to uplink” on the right; it is saved automatically and can be undone. Moving a device to another uplink resets it to the rule. A stretch shared by several devices is shown as fiber if any of them uses fiber.
- **Search**: every search box follows the same rules. Entries that start with your text come first and the matching letters are marked orange; matches inside a word come last (for “MI”, KeraMIcka is at the end). “MI-” with the dash lists only names starting with MI-. “D1” lists D01, then D10–D19; “D01” lists only D01. Several words separated by spaces must all match; Serbian letters can be typed without diacritics. In “Unassigned”, partial matches are listed under a note and “Select all” skips them.
- **Assigning unassigned IPs**: click “Unassigned”, filter, then tick entries or use “Select all”. Ticked entries stay at the top even when the filter changes; untick the ones you do not want, or click “Clear selection”; emptying the filter box also clears all ticks. Choose a device, click “Assign to device”, check the listed IPs and the device, then click “Assign”. “Undo” reverts it.
- **View**: scroll to zoom, drag to pan (phone: swipe with one finger to pan, pinch with two to zoom), pick an area to jump to it, or search by number, part of an IP, name or area. Click a device and a panel with its IPs, uplink and photos slides in on the right; click an empty spot, "Close" or press Esc to put it away. The **Workshop** setting in Area settings decides which workshop frame an area is drawn in; the area name does not matter, so renaming never moves it. To change it: click the area name → Area settings → choose the Workshop → Apply. The map first shows a preview; click Apply again to save. Uplinks stay the same. For areas that belong to neither, choose No workshop. The **Row** setting works the same way: Main process for areas such as crushing, flotation and dewatering; Auxiliary for areas such as water treatment, which go in the bottom row. A new area needs both settings; the default row is Auxiliary.
- **Edit**: add with "＋ Add" in the toolbar; everything else is in the details panel on the right and is saved automatically when you leave the field. "Undo" in the toolbar takes it back. Move a device with the move button or by dragging it on the map (on a phone, hold your finger on the device for about half a second first).
- **Group titles**: some devices have a title line that groups several IPs (for example "No.1 Switch"). To remove only that line, click "Delete title only, keep IPs" next to it. The IPs then sit directly under the device with the same details, photos and order, and "Undo" brings the title back. "Delete title and IPs" removes the IPs under it as well.
- **Unassigned**: IPs not yet connected to a device. **Data check**: reminders such as duplicate IPs; nothing is changed automatically.
- **Import / export** (one menu in the toolbar):
  - "Download HTML": an offline copy in one file. Opens in Chrome without a network and shows all devices, IPs and photos, with search, zoom and language switch. View only.
  - "Export CAD drawing": a ZIP. Extract it first, then open the .dxf in ZWCAD or AutoCAD (you can save it as DWG). Keep the `photos` folder next to it, otherwise the photos do not show.
  - "Export Excel" / "Import Excel": the IP list; on import you see the differences before anything is written.
  - "Export data" / "Import data": full backup or moving to another system; importing replaces the whole map.
- **"Version history"**: who changed how much and when; "Restore this version" goes back.
- **Someone saved first**: a red bar appears. Choose "Download my changes", then "Load the latest version". Offline changes stay on this computer and are saved when the connection returns.
- **Moving to another system**: "Export data" in the import / export menu, then "Import data" on the other system. Map, photos and names in all three languages come along. If the other system already has data, you are warned that it will be replaced. For first use you can also pick the old stand-alone HTML.

**Who can edit.** By default everyone can view and only system administrators can edit, export and import (export and import are separate permissions: "Both topologies: export" and "Both topologies: import files"). People without the permission do not see the edit buttons, and the server refuses their changes. To let others edit, a system administrator opens "Admin" → "Accounts & permissions" → "Roles & permissions":

- **Managers**: choose "Team group manager", open "Topology", set "Camera topology: edit" to "whole plant" and click "Review & save". There is one map for the plant, so every team group manager can then edit all of it.
- **Selected people**: create a new role, set "Camera topology: edit" to the whole plant, save it, then give that role to the person in the worker roster. Each person has one role only, so choose their present role under "Starting permissions" when you create the new one, then set the same sign-in method.

**After deploying the system to a new server** the map is empty. Import the data once:

1. In the old system click "Export data". You get one `.json` file (it includes the photos and can be tens of MB).
2. Sign in to the new system with an account that may edit, open "Camera topology", click "Import data" and pick the file.
3. The message shows the number of devices, IPs and photos. Compare them with the old system, then confirm.
4. Check a few devices: IPs, photos and names in all three languages. Role permissions are not in the file; set them again in the new system.

The exported files (the downloaded HTML too) contain real IP addresses and site photos. Do not share them publicly.

### 10.5 MPP MES (formerly WinCC monitoring)
"MPP MES", in the top row of the "Concentrator" page, and an item in the top menu of your team group (on a phone, under "More"). The collector sends WinCC data to this server in one direction only, and you view it on this page. **You can only look; equipment cannot be controlled from here.** At first only the system administrator sees it. Give other roles access under "Roles & permissions → MPP MES".

- **Top right** shows the state of each source and how much data arrived in the last hour. When it says "Offline" or "Data not updating", the equipment fades and values show "—". Old values are never shown as current.
- **Process diagram**: green is running (and moves), grey is stopped, blinking red is a fault, faded means no data. Zoom with the wheel or two fingers, drag to move (you can zoom out only as far as the whole diagram, and cannot drag past its edges). Click a machine for its values, then "Show trend"; **double-click a machine to open its trend directly**. "Full screen" keeps just the diagram and the row for switching diagrams; on a phone it turns to landscape by itself (hold the phone sideways). Return with "Exit full screen" or the back key. The numbers next to "Running", "Stopped" and "Fault" count the devices on this diagram; click to jump to one, click again for the next. A ⚠ after a diagram name shows how many faults it has. "‹" and "›" change the diagram. On a computer, tablet or unfolded foldable phone, full screen (when there is more than one diagram) lists all diagrams as buttons above the diagram; click one to switch to it, and the red number is its fault count. Buttons with a dashed border are data panels and open in a window.
- **Find device**: click "Find device" (or press `/`) and type part of a name or tag. You can also show only "Fault", "No data" or "Not here yet". All diagrams are searched, and a click takes you there.
- **Download HTML** (needs "MPP MES: export"; with edit permission it is under "Manage diagrams"): saves the diagram and the current values as one file that opens without a network. It contains real tags, so do not publish it.
- **List**: search tags and names. "Problems only" keeps bad, outdated and out-of-limit points. Tick up to 8 points, then "Show trends". For points you do not need, tick them and click "Disable selected" (edit permission): they are no longer shown, recorded or alarmed, and their history is kept. Find them under "Disabled points" and click "Restore selected" to bring them back.
- **Comment**: when a variable has a comment, it is shown in the list, diagrams, trends, alarms and reports; without one the variable name is shown. In the list click "Edit" and fill in any one language, the other two are translated automatically and can be corrected. If you change only one language, the other two are translated again; untick "If only one language changed, translate the other two again" to avoid that.
- **Export variables, Import variables**: above the list; they need "MPP MES: export" and "MPP MES: import", system administrators only by default. Exporting trends to CSV needs the export permission too. Export saves the filtered points as CSV. Edit it in Excel, then click "Import variables" (edit permission); rows are matched by the variable name in the first column. Put the comment in the Comment column in any one language. The changes are listed first and saved only when you click "Import". Rows that match the same variable, or whose column count differs from the header, are marked and not imported. If a variable name is only digits (such as 001), Excel drops the leading zeros when it opens the file directly; use "Data → From Text/CSV" and set the first column to text. Empty cells change nothing; existing comments are kept unless you tick "Replace existing comments too". Variables that are not in the system are not created, add them in the collector first. The other languages are translated in the background, a few minutes for several hundred points.
- **Getting comments from WinCC**: ① In MICA click "Export variables", then "Import variables → Download WinCC comment script". ② Copy both files to the computer with the WinCC project and, under the Windows account that opens the project, right-click the script, choose "Run with PowerShell" and pick that CSV; if the table has several sources, enter the code of the source on that computer, and run the script once on each WinCC. The script only reads and changes nothing in WinCC. ③ Copy the resulting `wincc-comments-….csv` back and click "Import variables". Tag comments exist since WinCC V7.4 SP1. If the script does not work, export the tags from WinCC to CSV (name in the first column) and import that file.
- **Trends**: each point has its own lane on a shared time axis. Hover to read a moment. Where data did not arrive the line breaks; it is not zero. The last minute or so is dashed at first and turns solid once stored. Drag left or right with the mouse (on a phone, drag the time axis at the bottom) to see other times, use "＋" and "－" to zoom, and "Back to live" to return to now. "Export CSV" opens in Excel.
- **Trend window**: double-click a machine to open it; the diagram behind keeps updating. Drag the title bar to move it and the bottom-right corner to resize it; on a phone it stays in the lower half of the screen. Slide across the curve to read values. Tick the signals to show at the top; with "Compare" on, double-clicking another machine adds its curves (8 at most). Readings in a data panel can be double-clicked too.
- **Display settings** (edit permission): set "Whole plant (default)" first. For a workshop that differs, choose it under "Applies to", tick "Custom" and change the item. You can choose which diagrams the workshop sees, whether diagram names show the prefix (folder name) and suffix (such as ".json"), which pages and columns appear, and more. Each employee gets the settings of the workshop their unit belongs to. Only diagrams are limited, not the tag list or trends.
- **Data output API** (system administrator, at the bottom of "Settings"): lets other systems read data. "Add a system" creates a key that is shown only once, so copy it straight away. "Add a push target" sends the latest values to a URL at a set interval; click "Send a test" first. Data can only be read; equipment cannot be controlled.
- **Trend groups**: choose points and a time span, click "Save as group" and name it. Later just pick the group; after changing the points click "Update group". Groups and your last selection belong to your account, so they are there on any computer, and others do not see them.
- **Alarms**: three tabs.
  - **Active faults**: faults reported by WinCC itself that have not cleared, newest first, updated automatically. Messages are shown exactly as in WinCC. Acknowledge them in WinCC; here you can only look.
  - **Fault history**: when a fault came in, was acknowledged and went out. Search by text, source, kind and date.
  - **Limits and offline**: what this system detects itself: connection lost and restored, and points outside their limits, with how many seconds it lasted.
- **"WinCC faults" near the top**: how many faults are active and the newest one, also in full screen. Click it for the list. On a phone there is only a bell and the number. "May be out of date" means WinCC fault messages are not arriving right now; hover over it for the reason. The line appears only after WinCC fault messages are turned on in the collector program.

**Drawing a diagram** (edit permission, on a computer): click "Edit diagram", pick a symbol on the left and drag it into place. Flotation has three symbols: "Flotation cell", "Square cell" (can be placed side by side in a row) and "Tank cell". Feeders have "Vibrating feeder" and "Apron feeder"; "Submerged pump" includes its pit and can show the level. For "Flow meter" and "Transmitter" choose only "Value shown"; the reading appears next to the symbol. On the right, enter its name and choose points for "Running signal", "Fault signal", "Level" and "Value shown". "Draw pipe": click to add a point, double-click to finish. Then "Save"; "Undo" takes back a mistake. Valves are "Valve", "Motorised valve", "Pneumatic valve" and "Knife gate valve": the running signal means open, grey is closed. For a level choose the signal and fill in "Empty at" and "Full at"; the liquid is drawn in proportion, for example empty 0, full 5 m and now 2 m gives 40%. "Liquid colour" is chosen per vessel or for all vessels on the diagram. Do not use red, it means a fault. If a symbol is wrong, click the machine and change it under "Change symbol" on the right; position, name and signals stay. The first time you can choose "Start from the sample". If one signal holds several states (a status word), enter the bit number in "Bit in status word"; the lowest is 0. If empty, "Running above" applies. To convert a value, fill in "Multiply before showing"; it changes only the diagram, not trends, alarms or reports. When you change the diagram width or height (in the properties on the right), the contents are centred automatically.

**Angle and reverse running**: select a device and click an angle under "Rotation" on the right. To keep diagrams tidy there are only a few fixed angles: a conveyor lies flat, at ±15° (the same slope across the plant) or upright; other devices use 0°, ±90° or 180°. The legs of a sloping conveyor stay vertical. Older free angles are shown as before, as an extra button, and change only when you click another angle. With several devices selected, "Same angle" turns them together. Conveyors, pumps, fans and other rotating devices have "Run in reverse", which only changes the direction of the animation; "Mirror" flips the symbol left to right. This is a drawing setting and does not show the actual direction on site.

**Tidy layout (multi-select and alignment)**: hold Ctrl (or Shift) and click devices and pipes, or Ctrl+drag a box on empty space (only items fully inside are selected). With two or more selected, the right panel offers: Left, Center, Right, Top, Middle, Bottom; Distribute horizontally or vertically (3 or more); Same width / Same height (as the first selected); font size for all; Copy, To front, To back, Delete. Drag any one to move them all; arrow keys nudge (Shift = 1 px). Ctrl+C / Ctrl+V copy and paste (also into another diagram), Ctrl+D duplicate, Ctrl+A select all, Undo to revert. Elements of an imported background cannot be moved and are not part of a group selection.

**Device variables and device window**: while editing, select a device → “Edit variables” → “Add variable”: enter a name (e.g. current, power), link a point, adjust unit and decimals if needed. Ticked “Show on screen” variables appear in a small card next to the device (drag it where you like; it moves with the device), the others only in the window. Confirm, then “Save”. When viewing, click the device or its card to see all variables, each with its trend; users with edit rights also get “Edit variables” there. The window is view only, nothing is written to the device.

**Ore bin (pile)**: use this symbol for a bin with level sensors. Place it, choose “Edit variables”, add one variable per sensor (up to 12) and tick “Draw as sensor”; if they are not evenly spaced, fill in “Position %” (from the left). Then fill in “Full height” and “Bin width”, and drag the feed left or right to where the conveyor discharges, or type “Feed position”. The feed has no position signal: change it here when the conveyor moves; it cannot be dragged while just viewing. Only the dots are measured heights; the surface runs smoothly through them, and the rest, including the peak under the feed, is an estimate for illustration only. A sensor without data is shown as a hatched section. Link the conveyor's running signal to see ore falling while it runs.

**Existing separate value boxes**: in edit mode with nothing selected, click “Group value boxes into devices…”. Suggestions are based on distance; check every row (“Leave as is” for those you keep), then “Apply”. A copy of the diagram is downloaded first; Undo also restores before saving.

**Adding symbols (library, no system update)**: while editing a diagram click "Library: add a symbol" at the top left, or "Manage diagrams → Symbol library".
- **New symbol from pictures**: click "Choose pictures", several at once if you like. A green picture means running, a red one a fault; if that is wrong, click the box and choose again. Enter the name, tick whether it has running signals and a level, check the preview on the right and click "Save". For a level, drag on the picture to mark where it is drawn. With a single picture a coloured frame shows the state.
- **Import symbol file**: a ready `.wincc-part.json` file, with moving parts. If the symbol exists and differs, you are asked before it is replaced.
- Added symbols come first in the list and work like the built-in ones. Changing a symbol changes every diagram; "Versions → Restore this version" takes it back. A symbol in use cannot be deleted, but can be disabled.

**Importing diagram files** (edit and import permission, on a computer):
1. Click "Import diagram files" and choose all the `.wincc.json` files at once, or drop them on the diagram.
2. The table shows each name, the number of devices and the signals. If a diagram with the same name exists, "Replace" is preselected; you can choose "New diagram" or "Skip" instead.
3. Click "Import". A backup of the diagrams being replaced is downloaded first.
4. Tags that are "not here yet" have not been received from the collector. Add the tags on that list in the collector; they link by themselves once data arrives, without importing again. Until then the device shows "No data".

If you chose the wrong file (password book, raw WinCC export, a file that still contains codes), its row says what it is and what to do.

**Automatic translation of text on diagrams**: after you import, draw or save a diagram, the system translates its name and labels into the other two languages in the background. They appear within a few minutes, with nothing to click. To fix a wrong translation, open "Manage diagrams → Label translations" and click "Edit"; it changes on every diagram with the same text and is never overwritten. For "Failed" items click "Retry failed" or type the translation. If you type several languages yourself while editing, yours are shown. Text inside an imported HTML page or image is not translated.

**Field check** (edit permission, also on a phone): click "Field check". Each device with a running, fault or level signal gets a mark: ? not checked, ✓ correct, ✗ wrong, ! the signal changed after the check. "Next" takes you from device to device. If the diagram matches the plant click "Correct", otherwise "Wrong" and add a note. "Correct" is not available while there is no data. "Download check record" (needs "MPP MES: export") gives a table for whoever corrects the diagram.

**Manage diagrams**: order, rename, export one, delete (a backup is downloaded first). "Back up all" saves everything in one file that "Import diagram files" can restore. "New diagram" and "Import HTML / image" are here too.

**Data panels and the parameter button**: a diagram with readings only and no drawing is a data panel. Choose it in the diagram list under "Data panels"; readings are arranged by tab and group. A blue dot and 1 = the signal is 1, a grey dot and 0 = the signal is 0, "—" = no data. To open a panel from a diagram: "Edit diagram" → "Parameter button" on the left → drag it next to the device → choose "Panel to open" on the right → save. If the panel has an alarm or a fault, the button shows "!". To keep a panel out of the diagram list, open it and click "Hide", or click "Hide" in its row in "Manage diagrams"; it still opens from the parameter button, "Find device" and "Manage diagrams". "Unhide" lists it again. To use it in another web page, open the panel, click "Embed elsewhere" and copy the address or the code. Viewers must be signed in and allowed to view MPP MES.

**Importing an existing picture**: click "Manage diagrams → Import HTML / image" and choose an HTML, SVG or image file; it is saved as a new diagram. Click a text or shape on it and choose a signal on the right: the value replaces the text, and running and fault change the colour. If the selection is too small, click "Select the group around it". Scripts and external images are removed; if something is missing, save the page from your browser as a single file and import that. WinCC picture files (.pdl) cannot be opened: import a screenshot, then add "Value box" and equipment from the left.

**Alarms**: in "List" click "Edit", enter the low and high limits, "for … s" for each, and tick "Alarm outside limits". For example, low limit 20 for 10 s means the alarm comes after the value has been below 20 for 10 seconds. If the value comes back, the count restarts; 0 = at once. Yellow in the list means the limit has just been passed, red means the alarm is confirmed.

**Alarms to more Feishu groups** (administrator): "Settings → More Feishu bots → Add bot", enter the address of the group's custom bot, choose what it gets (limits, offline, disk nearly full) and the sources, then click "Send a test".

**Reports to Feishu**: "Reports → New report", then choose every shift / daily / weekly / monthly, the time, language and points. "Preview" shows the latest period and "Send now" sends it at once. An administrator sets up the Feishu bot once.

Preview and Feishu show the sample arrival rate and valid data rate for each point. Both use the expected sample count as the denominator. Bad samples count only toward arrivals. Valid zeros count in statistics. Below the provisional 80% valid data threshold or with no expected samples, the report shows “Insufficient data, assessment deferred”. Missing samples do not imply equipment failure. Other points are assessed as usual.

**First setup (administrator)**:
1. "Settings → Add source", enter a name and the collector's IP, tick "Enabled" and click "Save".
2. Click "Generate key" and enter it in the program on the collector. The key is shown only once.
3. Install the collector program (64-bit, OPC DA and OPC UA, starts with Windows). See `collector/README.md`. If the collector cannot read WinCC, an operator station can read it and the collector only forwards the data; that is described there too.
4. When the top right says "Online", fill in names, units and limits for the points in "List".

**When no data arrives**: "Settings" shows the reason under each source, for example a wrong key, an old collector version, or no packets from that IP. Follow the hint.

**Deleting a source**: in "Settings" click "Delete" on its row, then "Save". Earlier data and names are kept. To use it again choose "Add source → Restore" and generate a new key. The collector keeps sending after this, so turn the source off there too.

You can change how long data is kept; a shorter time deletes the older data. The collector resends lost packets and fills gaps from a few minutes offline or a server update by itself. After a longer break, choose the period on the collector and send it again.

## 11. Administrators

Open "Admin".

### 11.1 Worker roster
Open "People & schedule" → "Workers".

- **Click a cell to edit it**, as in a spreadsheet. Press Enter or click elsewhere to save. On a computer you can also move with the arrow keys: Enter starts editing, Tab saves and goes to the next cell. For the role and active status, press Enter first to go into the cell.
- Use "Add row" to add a person. New people get **an account automatically**:
  - Roles with personal accounts sign in with the default password.
  - For management accounts, the username is the employee number.
- "Open accounts for people without one" creates accounts for everyone in the roster who still needs one.
- Use "Add column" to add custom columns, such as phone or certificate. You can rename or delete them.
- "Import Excel" / "Export Excel". Rows are matched by employee number. Check then confirm. People missing from the sheet are kept. Unrecognized headers become new columns. Marking a person inactive also disables their account; if they return, enable the account separately.
- Buttons on each row:
  - "Photo": uploaded photos are cropped to a square automatically.
  - "Account": open an account, reset the password, disable or unlock it. Except for the system administrator, you do not see this button for people with more permissions than you.
  - "Long-term schedule": set a personal cycle or change teams.
  - **"Delete"** (red and last): deletes only people **whose records have never been used**, such as test entries or mistakes, along with their accounts. If the person has tasks, attendance, overtime, sign-ins or audit records, the system tells you where the record was used. Turn off "Active" to keep their history.
- In the "Role" column, choose "Shift leader", "Deputy leader", "Team member" or a custom role.
- **"Exam result"**: a column next to the name shows the result, for example "85% (17/20)", and whether the person passed.
  - Choose which exam to show in the "Exam result" list above the table; it starts with the most recently ended exam. "No results" removes the column. The choice is only yours and is remembered on this device.
  - Only ended exams that are not hidden are listed. "—" means the person was not assigned; "Awaiting review" means some answers still need checking.
  - People who build or review exams can click a result to see the answers and comment.
  - The permission "See exam results in the worker roster" decides who sees the column; see [11.2](#112-roles--permissions).

### 11.2 Roles & permissions
Open "Admin" → "Accounts & permissions" → "Roles & permissions".

You set up one role at a time, in the same way on a phone and a computer.

1. Choose the role: on the left on a computer, in the list at the top on a phone.
2. Permissions are in 10 groups (Tasks, Projects & inspections, Equipment, Spare parts, Attendance & schedule, People & teams, Training & exams, AI, Topology, MPP MES). Click a group to open it. The number on the right shows how many are allowed.
3. Set permissions in any of these ways:
   - **"Quick set"**: common levels for the group, for example "View only", "Daily upkeep" and "Full control" for equipment.
   - **Choose a scope** for each permission.
   - **"Copy from another role"**: take over all permissions of another role, then adjust them.
4. Click **"Review & save"** at the bottom, check the list of changes and click "Save". Nothing applies before that; "Undo" drops all changes. A warning appears here if a related permission is missing, for example confirming issues without being able to view stock.

Scopes:
  - **"no"**.
  - **"own only"**: tasks the person leads or works on, and photos they uploaded.
  - **"own team"**: includes teams shown together that day.
  - **"own workshop"**: all teams in the person's workshop.
  - **"whole plant"**: all workshops. People with "View tasks" at this scope (for example, a plant manager) can switch workshops in the top bar.

- Use "Search permissions" or tick "Allowed only" to shorten the list.
- **"Name & settings"**: the role name, the sign-in method ("Management account (username + password)" / "Personal account (photo + personal password)") and "Show on its own on home page", which lists the role separately at the top of the shift's people list. Roles you created are also deleted here.
- **"Who can use it"** (only with several workshops, also under "Name & settings"): a "Built-in (whole plant)" role can be chosen in every workshop, and permission changes apply plant-wide; a role for one workshop is not in the other workshops' role list and cannot be chosen there (people on loan still show their own role name). Roles are listed in these two groups on the left. If people in other workshops still have the role, change their role first. "Team member" always stays plant-wide.
- **"New role"**: enter a name and choose the starting permissions (minimum, or a copy of an existing role). With several workshops, a new role is for the current workshop by default; you can also choose "Built-in (whole plant)". Then give the role to people in "Workers".
- On a computer, **"Compare roles"** shows all roles in one table; tick "Differences only" to see where they differ. The table is read-only.
- If you are told that someone else just changed the role, the page already shows the latest version; make your changes again. If you are told that the page is outdated, refresh it.
- System administrators are unrestricted. The built-in "Workshop manager" role can manage almost everything in its workshop, including the roster and teams. See [12.3](#123-workshop-administrators).
- **See exam results in the worker roster**: no / own team / own workshop. By default only system administrators and workshop managers see them; choose "own team" to let team leaders see them. Only the result is shown, not the questions or answers.
- The roster has four separate permissions: details, assigning roles, accounts and personal long-term schedules. They can go to different people.

### 11.3 Accounts
Open "Admin" → "Accounts & permissions" → "Accounts". This page lists all sign-in accounts. Create **system administrator** accounts here. Open other accounts in the worker roster. Click "Account" to change the username or password (the same window as in the roster); you can also unlock and disable accounts. Use "Relink" to link an account to the right person in the roster. For example, link an old team leader account such as t1_leader1 to the actual team leader. The username, password and history stay the same. If the account automatically opened when that person became a team leader has never been used to sign in, it is automatically deleted. Then delete or disable the old roster entry (the person with the same name as the account). You can **delete** administrator accounts that have never signed in. Accounts linked to roster entries are deleted together with the person in the roster.

If "**Left, can still sign in**" appears next to the heading, tick it, check the people and disable their accounts (earlier Excel imports did not disable the account).

With several workshops, the accounts of the current workshop are shown first; use the list at the top right to choose another workshop or "All workshops". System administrator accounts are always shown.

### 11.4 Settings
- **"System name".** Shown in the top bar, on the sign-in page, in the browser tab and as the name of the app installed on the desktop or the phone home screen. When the name is MICA, the browser tab and the desktop app window title show the full name and slogan in the interface language. The browser usually updates an installed app (new name and icon) by itself within a few days, sometimes after asking you to confirm; if it doesn't, uninstall it and install it again. Enter it in any language and the system translates it automatically.
- To rename or hide top menu items, use "Admin" → "Menu settings"; see section 12.3.
- **"Alert settings".** Set "Open longer than (hours)" and "Still open after N handovers".
- **"Default password for new workers"** (at least 6 characters). Change `123456` before going live. "Show the default password on the sign-in page" helps new workers sign in for the first time. Anyone on the factory network can see it. Turn it off once everyone has changed their password.
- **"AI API".** Set "Base URL", "API key" (only the last 4 characters are shown), "Standard model" and "Analysis model". Under "Model and thinking per feature" you can choose a model and switch "Thinking" for each feature: an empty model uses the default; thinking can make answers more accurate but slower and more expensive, so leave it off for translation. Click "Test connection" first (every model in use is tested), then "Save".
- **"Access address (server IP)".** This changes only the address of the system, not the computer's (Windows) IP. If the server IP changes, update it here. After you click "Save and apply", wait about 10 seconds and open the new address. Phones can keep the same certificate. If you have yet to change the computer's IP, enter both addresses first: "old address, new address". If the IP has changed and the old address no longer opens, use `http://127.0.0.1:8000` on the server computer to edit it. See deployment guide 9.4.
- **"System update".** Click "Check for updates" to see whether there is a new version and what changed. Then click "Update…", enter your administrator password and click "Start update"; you do not need to go to the server. The system keeps working during download and preparation, is then down for a few minutes, and the page reloads by itself at the end. A backup is made first, and if the update fails the previous version is put back. Avoid shift handover. The server needs internet access; Windows server only. "Update history" shows when each update was made, by whom and what changed (described in Chinese); records are kept permanently, including updates run by script on the server. If the list of changes was not downloaded, click "Try again". If the program repository is private, first click "Set token…" and enter a read-only GitHub token; a warning appears here when it is about to expire, so replace it in time. See deployment guide 9.3.
- **"Feishu bots".** All Feishu group bots are managed here, up to 10 (the existing "Shared bot" is not counted).
  - Click "Add bot", enter a name and the address of the group's custom bot, tick the reports and alarms this group gets, save, then click "Send test". The same message can go to several groups.
  - "Last sent" under each bot shows the time and result. To stop messages for a while, click "Disable"; the settings are kept.
  - "Sending is not on yet" means the report itself is not turned on; WinCC reports are turned on under "Reports".
- **"Storage & backup".**
  - "Backup folder" (another disk is recommended).
  - **"Second copy (optional)".** Use a USB drive, a local network share or the sync folder of a cloud drive such as OneDrive, Nutstore or Baidu Netdisk. The cloud client uploads it automatically.
  - Check the last backup result or use "Back up now".
  - **"Restore from backup".** Choose a backup by time and click "Restore…". Enter your administrator password and "RESTORE" to confirm. The system pauses for a few minutes, then reloads automatically. Restoring **replaces the whole current database and all photos** with the backup. Entries made after that backup are lost. The system **automatically backs up the current data before restoring**. If you chose the wrong backup, restore that new copy to get back to where you were. Restore works for the entire system at a point in time. You cannot restore individual entries. It only works on a Windows server. If the system will not open, run `restore.ps1` on the server (see deployment guide 10.3).
  - **"Server alert language".** Choose Chinese, Serbian or English for watchdog pop-ups and event logs on the server. This is for whoever looks after the server and is independent of the page language.
  - **"Archive original photos".** Original photos older than N months are moved to another disk automatically. They still display in the system.

  The system backs up automatically every day at 03:40. Check once a week that the latest backup succeeded.

- **Alerts.** Administrators see a **red warning at the top of the home page** if a backup fails, there has been no successful backup for more than a day, or the disk has less than 5 GB or 10% free. If the service stops, the page will not open. The server watchdog checks every 5 minutes, restarts a stopped service automatically and shows a pop-up on the server computer (see deployment guide 9.5).

**Repair cards**: “Let AI draft a card when a task is done” is on at first. If turned off, no new cards are drafted; existing ones can still be viewed and confirmed. Tasks done while it is off are not drafted later.

### 11.5 Glossary
The glossary lists technical terms such as ball mill, flotation machine and conveyor in all three languages. Translations use the terms in this list. You can add, edit or delete entries, and use "Import CSV" / "Export CSV" so Serbian colleagues can check them. Use "Retry failed" for tasks whose translations failed.

**Translation table** (the second tab on the same page): translations of diagram text, equipment names and drawing phrases. The same text is translated only once. Click "Edit" to fix a wrong translation; it is never overwritten. Diagrams change the next time they are opened; change saved names on the equipment itself, and drawings use the new translation only after they are translated again.

### 11.6 Audit log
Every change, sign-in, handover and export is recorded here as "who did what to which item: old → new". Filter by account, type or date, or search by the code or name of a spare / equipment part. Click a record to see which fields changed. Records cannot be edited or deleted.

Click any record to open it. A task opens its task details. Everything else (parts, spares, spare part alerts, people, settings and so on) opens "Change details", which lists everything that changed, including what was recorded when an item was created or deleted. If the item still exists, the "Open: …" button at the bottom right shows it as it is now. Passwords, keys and server addresses are only marked "changed".

### 11.7 Export to Excel
In the task list or Attendance, click "Export to Excel". Choose "Period", "Team", "Worker" and "Sheet language". The export includes these sheets:
- Task details.
- Workload by person (hours and overtime).
- Attendance.
- Shift log.
- Equipment checks (one row for each piece of equipment of each task: check result, part, fault category).

When several people take part in a task, each gets the time they took part: the whole stage by default, or only their own periods if set (see “Time per person” under hand-over). If one person worked on several tasks at the same time, the overlapping time counts only once in their total (e.g. two tasks from 8:00 to 10:00 = 2 hours in total).

### 11.8 Training & exams: question bank
Open "Manage" → "Training & exams" (under "More" on a phone). It is visible to system administrators, workshop managers and people whose role has "Question bank and answers". Each workshop has its own bank. It contains the answers, so **do not give this permission to people who will take the exam**. Building exams and results are described in 11.9, taking exams in 5.6.

**Import questions**
1. Click "Import" → "Choose Excel" → "Check". Pictures are read too.
2. Look at the result: fix red errors in the Excel file first; yellow warnings do not block the import.
3. Questions are saved only after "Confirm import". Importing the same ID again updates the question and does not create a duplicate.

**Check answers**
- A new question is "To check". Open it, look at the text, the picture and the answer marked in green, tick "Languages checked" and click "Checked, correct". The next question opens automatically.
- **Many questions at once**: tick the boxes in front of the questions (the box in the header selects the page, "Select all N" selects everything matching the current filters), click "Mark selected as checked", choose the checked languages and confirm. Questions without an answer are skipped and listed; questions where every option is correct need an extra tick. First make sure someone has gone through the answers.
- You can also click "Export to Excel", fill in the "Checked" cell with the checked languages (for example `EN;SR`) and import the file again. The person importing is recorded as the reviewer.
- When every option is correct you get a warning and must confirm that you want to keep the question; in Excel, add `ALL` as well.
- After changing the question, answer or picture, it must be checked again.
- Use "Disable" for questions you do not need; they are not deleted.

### 11.9 Training & exams: build and assign exams
Open "Manage" → "Training & exams" → "Exams". It is visible to system administrators, workshop managers and people whose role has "Build and assign exams, see results". People without the question bank permission do not see answers.

1. Click "New exam" and enter the name, opening time (empty = opens when published), closing time, time limit and pass mark.
   - "Show correct answers and explanations after the exam": if off, candidates still see which questions they got wrong, but not the correct answers. You can change it under "Open" after publishing and after the exam.
2. Questions: "Random pick" adds questions by category, type, difficulty and number, and can be used several times; "Pick questions" is for choosing by hand. Only checked questions can be used. Click "Remove" for one you do not want. Questions are ordered automatically: single choice, true/false, multiple choice, fill in; "Move up" only moves within the same type.
   - "Shuffle questions" (off by default): questions are shuffled for each candidate, but only within the same question type.
   - "Shuffle options" (on by default): options are shuffled for each candidate. Turn it off if there are options like "All of the above" or "A and B"; the options are listed under each question.
   - These two settings cannot be changed after publishing.
3. Candidates: tick a whole team or single people. People who can see the questions or have no account cannot be chosen.
4. "Save draft" to continue later, or "Publish". **After publishing, questions, times and the list are fixed** and candidates see a notice on Home.
5. After publishing, "Open" shows each person's progress. You can "Add people", "Withdraw" someone who has not started, or "End early".
6. Click "Hide" for an exam (or draft) you no longer want in the list. To get it back, tick "Show hidden" and click "Restore".
   - It only leaves the "Exams" list and is not deleted: candidates still see their results, and with "Show hidden" ticked you can still view and export the results.
   - An exam that has not ended cannot be hidden: click "End early" first, or wait for the closing time.
   - You are warned if answers are still awaiting review; hidden exams give no reminder in the list.

- The exam languages are those in which every question has been checked; the editor shows them.
- Everyone gets the same questions. When shuffling is on, question numbers or letters A, B, C, D may not match other people's. The order is set when a person starts and stays the same if they leave and come back.
- "Paper" and "View" show the numbers and letters of the paper; candidates see the same question numbers and option letters they saw during the exam. In comments, describe the question instead of giving its number.
- Exams not submitted in time are submitted automatically; people who have not started by the closing time are marked absent.

**Results, review and comments** (after publishing, click "Open")
- "Progress" shows each person's score and whether they passed; "View" opens the answers and comment. "Export Excel" gives results, scores by category and the correct rate per question.
- "Review": fill-in answers the program could not mark, without names. Click "Correct" or "Wrong"; it applies to everyone who wrote the same and can be changed later.
- With many different answers, click "Ask AI" first: each one gets a suggestion and a reason. If you agree, click "Accept AI suggestions"; mark the ones the AI is unsure about yourself. **The AI only suggests; nothing is scored until you confirm.**
- "Paper": correct rate per question. If the stored answer is wrong, click "Fix answer", correct it or cancel the question and enter a reason; everyone is rescored at once. Fix the question bank separately.
- The comment is first written by the program and replaced by an AI comment a few minutes after the exam ends. Use "Edit comment" to change it; editing one language is enough. When a score changes, the AI comment goes out of date; click "Rewrite AI comments".
- This needs the permission "Review, fix answers, edit comments", which by default only system administrators and workshop managers have. System administrators can turn off "AI comments and suggestions" above the exam list.

### 11.10 Feedback (system administrators)
"Admin → Feedback" lists everyone's problems and suggestions with the sender, the page they were on and pictures. Click "Handle" to change the status ("New" / "In progress" / "Solved" / "Declined") and write a reply; the sender sees it under "My feedback". The system does not notify you of new feedback, so open this page now and then.

## 12. Multiple workshops (plant-wide use)

The whole factory uses one system. Each workshop (for example, electrical, mineral processing or mechanical repair) uses it like its own system. Workshops can hand over tasks and lend staff to one another.

**MICA home**: people who see the whole factory (administrators, those who can switch workshops or view the operations overview) land on “Operations overview / Mine / Concentrator / Marketing” after signing in; the name at the top left brings them back. “Concentrator” lists the workshops; open one and pick a team group. Workshop names and which group belongs where are edited under “System settings”. Everyone else goes straight to their own page. Daily production data is still under development.

Company-wide functions are under “System” in the top bar: divisions, system settings, accounts and permissions, glossary, audit log, feedback. The last five can also be opened from the bottom of the “Admin” menu on a team group page (on a phone, “More”); use “← Back to …” to return.

Management by level: the system administrator appoints division and workshop admins on their pages (password accounts only). A division admin uses “Division management” on the division page (workshops and team groups); a workshop admin uses “Workshop management” on the workshop page (team groups). A group admin uses “Management → Roles and permissions” inside the group to set up that group’s roles, granting no more than their own permissions.

People lists exist at four levels: the system administrator uses “System → People” for the whole company; division and workshop admins use “People” on “Division management” and “Workshop management” to add people, open accounts and assign roles (up to group admin). A person can belong directly to the company, a division or a workshop (not scheduled, no tasks) and signs in with a username and password. Only the system administrator can change an administrator’s account.

Inside a team group of their area, division and workshop admins have the same rights as that group’s admin (tasks, schedule, attendance and so on); switch groups with the group name at the top left.

The fixed buttons in the top row and workshop row (overview, System, MPP MES, whole plant) can be renamed, hidden and moved by the system administrator under “System → Divisions”, card “Fixed buttons” (“System” cannot be hidden).

The system administrator can add, rename and delete divisions and workshops under “System settings”, and reorder them with “Up” and “Down”. A division with workshops or a workshop with team groups cannot be deleted; the concentrator always stays.

### 12.1 Workshops (system administrators)
Open "Settings" → "Workshops". Add a workshop (enter its name in one language and the system translates it), rename, disable or delete it.
- With one workshop, workshop names and controls stay hidden, just as before. After you add a second workshop, the sign-in page shows the workshop name and “Switch workshop”.
- Existing teams, workers and equipment stay in the original workshop. After an upgrade it is called "Default workshop". Rename it to its actual name.
- Disabled workshops are hidden from the overview. Only empty workshops can be deleted (no teams, workers, equipment and so on), and at least one must stay active. For a disabled workshop, regular inspections are no longer created and tasks cannot be created for or handed over to its teams; unfinished tasks can still be completed.
- **"Default fault category"** (optional): the category preselected when people in this workshop fill in check results, for example "Electrical" for the electrical workshop, "Mechanical" for the mechanical workshop. It is only a preselection and can be changed; empty = no preselection.

### 12.2 Add teams and workers to a new workshop
1. Click the workshop name in the top bar and switch to the new workshop. System administrators can switch. "Plant overview" is also in this menu.
2. Add that workshop's teams under "Schedule" → "Teams" (for example, four rotating main teams and a day team). Each workshop has its own main teams, handover order and schedule checks.
3. Add people under "People & schedule" → "Workers". New people belong to the current workshop. Set the person in charge to "Workshop manager".

### 12.3 Workshop administrators
The built-in "Workshop manager" role has all permissions set to "own workshop". It uses a management account.
- Within the workshop, the role can manage all tasks, handovers, attendance, shift changes, overtime, projects, inspections, equipment and exports. It also has access to **"Workers"** (add people, edit details, change teams, set roles, open accounts, set personal schedules, import and export) and **"Teams"**. When creating a task, the administrator can choose a team and assign anyone in the workshop.
- The role cannot manage other workshops or assign roles with "whole plant" access. Workshop management, roles and permissions, accounts, glossary, settings and the audit log are for system administrators.
- Only system administrators can add or remove custom columns in the roster.
- **"Menu settings"** ("Admin" → "Menu settings"): rename, hide and show items in your workshop's top menu. Other workshops are not affected.
  - "Edit" changes the name. Enter one language and the others are translated automatically; all empty means the default name.
  - "Hide" takes the item out of the menu; no data is lost. "Show" brings it back. Home and Admin can only be renamed.
  - "Attendance" and "Schedule" are tabs inside "People & schedule" and can be renamed or hidden separately. If you hide "People & schedule" itself, people with a roster permission still open the roster from "Admin" (team leaders from the top menu).
  - Others see the change after they refresh the page. "Roles & permissions" keeps the original names.

### 12.4 Work between workshops
- **Hand over to another workshop.** Choose a team under "Other workshops" during handover. The receiving workshop sees the task under "Received from previous shift" on the home page. The card shows its origin, for example "← Electrical workshop · Team 3". After handover, team leaders in the original workshop cannot see the new task unless they take part in it.
- **Borrow staff.** In Attendance, use "Batch assign" to assign people from another workshop to cover a team in yours. They appear among your workshop's people on duty and can be assigned tasks. Hours are credited to the people who worked them.
- **Move someone to another workshop.** Change their team in the worker roster to a team in the other workshop. System administrators and anyone who can manage both workshops can do this. Earlier attendance stays the same.

### 12.5 View the whole plant
- System administrators and roles with "View tasks" set to "whole plant" can switch workshops in the top bar. They can see each workshop's home page, handover, attendance and schedule. You can add a role like "Plant manager" in "Roles & permissions".
- Other people can see only their own workshop.
- People from other workshops are shown only by name and team (needed for borrowing), without employee number, custom columns, attendance or equipment repair history. Everyone can see the equipment list and documents.
- Each browser tab remembers its own workshop, so tabs do not affect each other.
- Shift times, holidays, the default password, alert settings, the glossary and custom roster columns are shared: a change applies to every workshop, and those pages say so.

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
Check that day's entry in "People & schedule" → "Schedule" for a shift change or holiday setting. Administrators should check the cycle and "First day of cycle" under "Teams".

**Does someone who works in separate morning and afternoon periods appear on both shifts?**
The shift with the most overlap applies (7–12 and 14–17 count as Day). Attendance and handover are recorded on Day. During the break, the system shows "On break" and the return time. They do not count as on duty during the break, but you can assign tasks to them. They still work from 15–17, so they also appear in the preview for the next shift (Middle) with "until 17:00" and count as on duty there.

**Someone from a team without a fixed schedule was assigned today but doesn't show on the home page?**
After you assign a shift in "Attendance" or set a personal cycle, that team normally counts as working the shift. It appears with the other teams on the shift, and the calendar shows "by members". If the team has a "Team shift change" that day, that change takes priority and the team does not count as on shift. The person still works, appears with the main team on that shift and can be assigned tasks.

**Does your phone say the connection is not secure, or does "Personal account" say it cannot reach the server?**
Install the root certificate once using the instructions at `http://server/install` (on an iPhone this is required, and it must also be switched on under Settings → General → About → Certificate Trust Settings). Then tap "Retry" on the sign-in page.

**Forgot your password or got locked out?**
Ask your team leader (for a member's personal password) or an administrator to reset or unlock it.
