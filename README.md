# Oura Explorer

Upload your Oura ring export and find out what moves your sleep.

**Live site:** https://oura-explorer.streamlit.app

Christopher Freeman · Final project for ECO 395M (Python, Databases, and Big Data) · UT Austin, Fall 2026

## The goal

I wanted a way to look into my own Oura sleep data and find any trends or relationships that might help with my own sleep issues. The Oura app, for all that it collects, could not do that for me: its AI assistant is not good at finding patterns, particularly over time; much of what the ring records is visualized poorly, if at all; and there is no means of comparing one period against another. Oura Explorer is my answer: a site where any Oura user can upload their export, choose the sleep measure that matters most to them, and see what is linked to it.

My interest is not purely academic. In the months before I got the ring, I was averaging less than four hours of sleep a night, falling asleep in traffic, and miserable both at work and away from it. A sleep study ruled out apnea. Quitting vaping, which I did at the same time I started wearing the ring, helped significantly, but my sleep is still a problem, and what remains of it is harder to explain. Was I working out too hard? Were certain times of day worse than others? I wanted to know whether any small, correctable habits were hiding in the data.

The site opens on my own export, and every finding below comes from it: 269 nights, from January 3 to September 29, 2026.

## What the site does

The site opens with a question: *What matters to you?* You answer by choosing one of ten sleep measures (REM, time asleep, deep sleep, HRV, lowest and average heart rate, time to fall asleep, final wake-up time, sleep score, or sleep efficiency), and the page rebuilds itself around that choice: your average night, how it has moved over time, and a ranked list of every factor tested against it. **Upstream** asks what may affect a night's sleep; **Downstream** asks what that night may affect the next day. A second page, **Compare periods**, makes no claims at all; it just puts the numbers from two date ranges next to each other. An uploaded export is used for that visit only, and the site never opens the tag or note files.

## The data

### Source and collection

All of the data comes from Oura's full account export, requested through the Membership Hub ([instructions](https://support.ouraring.com/hc/en-us/articles/360025441594)). Mine took more than a week to arrive, which is its own argument for the API version listed under Extensions.

**The ring** collects nearly everything. From heart rate, heart rate variability (HRV), breathing, movement, and skin temperature, Oura's algorithm classifies each 30-second window of the night as awake, light, deep, or REM ([Oura on sleep](https://ouraring.com/blog/how-does-the-oura-ring-track-my-sleep/)). During the day, Oura estimates physiological stress from much the same signals ([Oura on stress](https://ouraring.com/blog/inside-the-ring-daytime-stress/)), but only during periods of little or no movement ([Oura support](https://support.ouraring.com/hc/en-us/articles/21205822135315)); in the export, these arrive as stress or calm readings about five minutes apart.

**My Polar watch** supplies workout intensity. Its heart rate reaches Oura through Google Health Connect, which Polar's app writes to ([Polar](https://support.polar.com/us-en/flow-app-health-connect)) and Oura's app reads from ([Oura](https://support.ouraring.com/hc/en-us/articles/10786105824531)); every row of the file is tagged `google_health_connect`.

### Files and columns

The site reads six files and ignores the rest.

| File | Columns used | What they hold |
|---|---|---|
| `sleepmodel.csv` | `id`, `day`, `bedtime_start`, `bedtime_end`, `time_in_bed`, `total_sleep_duration`, `rem_sleep_duration`, `deep_sleep_duration`, `latency`, `average_hrv`, `average_heart_rate`, `lowest_heart_rate` | One row per sleep period, naps included. Durations are in seconds; `latency` is the time taken to fall asleep. |
| `daytimestress.csv` | `timestamp`, `recovery_value`, `stress_value` | The timed stress and calm readings. The export's labels are swapped: `recovery_value` holds stress and `stress_value` holds calm. |
| `heartrate.csv` | `timestamp`, `bpm`, `source` | The ring's heart rate, tagged awake, rest, workout, or live. |
| `stepcount.csv` | `timestamp`, `steps` | Steps per minute. |
| `dailysleep.csv` | `day`, `score` | Oura's sleep score, 0 to 100, one per day. |
| `importedheartrate.csv` | `timestamp`, `bpm` | Heart rate from the watch. |

Seven of the ten sleep measures come directly from `sleepmodel.csv`; final wake-up time is `bedtime_end`, sleep efficiency is time asleep divided by time in bed, and sleep score comes from `dailysleep.csv`.

### What the data leaves out

The export is silent on much of what plausibly matters. The largest omission, at least in my case, is food: I have noticed that how late I eat, and how close to bedtime, seems to make a difference, and nothing in the export lets me test it. Caffeine, alcohol, screen time, and light exposure are missing as well.

### What is in this repo

The six files from my own export are in `demo-data/`, unmodified apart from compressing the largest, so that anyone can reproduce my results exactly. My tags, notes, and location files are not; some of what I tagged is not something I care to publish.

For about a week in late May, I wore the ring only to sleep, because I had been checking the app and the data far too often. The gap is visible in the data, and it is a fair measure of how much room this problem takes up in my life.

## Methodology

### From export to nights

DuckDB does the heavy lifting. Each visit gets its own in-memory database, and SQL reduces roughly 1.8 million rows to one row per night (the queries are in `oura_explorer/sql/`). The page's averages and trend charts are SQL as well; Python takes over only for the regressions, and Streamlit serves the site. I chose DuckDB over a server such as Postgres because the project runs after a single install, and because an uploaded export never touches a disk and is gone when the visit ends.

A **night** is the longest sleep period beginning between 3 PM and 3 AM; any other sleep of ten minutes or more is a nap. **Normal bedtime** is my average bedtime over the previous 60 days, and the **day** runs from waking until three hours before it, so that tonight's bedtime cannot leak into the day's numbers. For me, the day ends at about 4:40 PM; I am usually in bed around 8.

### The factors

The site tests fourteen factors, listed here in the order the day unfolds.

| Factor | What it measures |
|---|---|
| Previous night's sleep | How long I slept the night before the one being measured |
| Weekday or weekend | Whether the night begins on a Friday or Saturday |
| Bedtime regularity | How much bedtime varied over the previous 7 nights |
| Workouts | Minutes at 80% or more of my top heart rate (142 bpm and up) |
| Daytime stress, calm time | The share of the day's readings showing high stress, or calm |
| Steps | Steps per hour during the day |
| Daytime nap | Whether I napped during the day |
| Later or earlier than normal | Tonight's bedtime minus normal bedtime, with late and early nights estimated separately |
| Hours awake | Time from waking up to going to bed |
| Stress, heart rate, and steps before bed | The same measures over the last 2 to 3 hours before bed |
| Evening nap | A nap between the end of the day and bedtime |

### How each link is measured

Each row is its own regression, built on three choices.

**Compare nights that are close in time.** A person's routine changes over the course of a year, and mine certainly did: between late May and late July, my typical bedtime drifted almost an hour and a half later. Set a night in January against one in July, and part of the difference is simply the calendar. Each regression is therefore fit on pairs of nights no more than 15 days apart, relating the change in the sleep measure to the change in the factor.

**Control only for what came before.** Each row accounts for what happened earlier in the day and nothing that happened later; a bedtime row that held time asleep constant, for instance, would conceal most of what a late bedtime does. Workouts sit ahead of the rest of the day because a hard workout can raise that day's stress readings, so the two naturally go hand in hand. When two factors move together too closely to separate, as bedtime and hours awake do, the site says so.

**Ask how often chance alone would do as well.** The site builds 10,000 simulated versions of the sleep measure in which the factor has no effect, each assembled from the real nights (a recursive-design wild bootstrap, after Gonçalves and Kilian, 2004); the share at least as strong as the real result is the p-value. A row earns *strong evidence* if it survives a correction for every row tested against that measure (Benjamini-Hochberg, q < 0.05), *some evidence* if p < 0.05 on its own, and *no clear link* otherwise. No row is tested on fewer than 60 nights.

Downstream runs the same machinery in reverse, and an Advanced view shows the regression behind any row and refits it four other ways, to show whether the result depends on how the nights were compared.

### The noise test

The labels did not start out that way. The first version took its p-values from the standard large-sample formula, and I had no reason to doubt it until I fed the site random numbers in place of my sleep and counted how often a row reported a link anyway. The right answer is about 5 times in 100; the site did it 7 times using all of my nights, 14 using 60, and 24 using 30. If random numbers can earn "some evidence," the label is not worth much.

The simulations were the fix, holding at about 5 in 100 however many nights there are. They also cost me results: of the 650 on my demo (ten measures, two directions, three date ranges), 77 changed labels, and every one became weaker. It was a great deal of work to become a little more accurate and somewhat less impressive.

## Findings

On my full data, the site tests 230 relationships across the ten sleep measures and both directions: 18 earn strong evidence, 26 some evidence, and 186 show no clear link. The table lists every Upstream link it found for REM and time asleep.

| Sleep measure | Factor | Estimate | 95% CI | Label |
|---|---|---|---|---|
| REM | Later than normal, per hour | −5.2 min | −8.3 to −2.1 | Strong evidence |
| REM | Hours awake, per extra hour | −2.6 min | −4.9 to −0.4 | Some evidence |
| REM | Daytime nap, nap day vs. not | +7.1 min | +0.4 to +13.7 | Some evidence |
| Time asleep | Later than normal, per hour | −20.3 min | −31.1 to −9.4 | Strong evidence |
| Time asleep | Hours awake, per extra hour | −13.3 min | −19.5 to −7.1 | Strong evidence |
| Time asleep | Earlier than normal, per hour | +23.9 min | +4.7 to +43.1 | Some evidence |
| Time asleep | Daytime stress, per 10-point increase | −10.4 min | −20.4 to −0.4 | Some evidence |
| Time asleep | Heart rate before bed, per 5 bpm | +9.7 min | +0.04 to +19.3 | Some evidence |

1. **The clearest result is also the least exotic: bedtime.** Each hour I go to bed past my normal bedtime is associated with roughly 5 fewer minutes of REM and 20 fewer minutes of sleep, on nights that average about 50 minutes of REM and under five hours of sleep. Hours awake tells the same story, but a late bedtime and a long day are largely the same event, and the site cannot divide the result between them.

2. **Most of the REM loss is simply the shorter night.** A night 20 minutes shorter would carry about 4.1 fewer minutes of REM whatever the cause. The remaining 1.1 minutes may belong to the late bedtime itself or to nothing at all; their confidence interval includes zero.

3. **I was not, as far as the data can tell, working out too hard.** Each additional 15 minutes of hard exercise goes with about 1.7 fewer minutes of REM, but the interval runs from 3.6 fewer to 0.2 more. Steps, calm time, weekends, bedtime regularity, the previous night's sleep, and stress and steps before bed likewise show no clear link to either measure, which means only that nine months of my data cannot tell the difference.

4. **More REM, fewer naps.** Downstream, every extra 15 minutes of REM is associated with a roughly 6 percentage point lower chance of a daytime nap the next day (95% CI: 1.5 to 11; some evidence). Those are percentage points, not percent: I nap after about one night in eight, so six points is nearly half of that.

5. **How nights are compared matters, perhaps more than anything else I learned.** REM's bedtime result holds within 7 days and within 30, but weakens to some evidence across the whole year, a comparison that changes 16 of the 140 Upstream labels. Real data cannot say which version is wrong, so I tested it on simulated data with a slow drift across the months and no true link: the whole-year comparison reported a link about 12 times in 100, twice the rate of the 15-day comparison. The exact figure depends on how much drift I built in; the direction does not.

## Limitations

### Of the analysis

- These are associations within one person's nights, not evidence of cause. Something the export cannot see, a late dinner for instance, could be behind both a late bedtime and a short night.
- "Some evidence" will be wrong about 5 times in 100 for any single row, and the correction behind "strong evidence" covers one sleep measure at a time, not all 230 tests.
- Downstream labels on short date ranges run slightly hot: on simulated data with no link, rows using only the last three months reported one about 7 times in 100.
- One result I cannot explain, and would not act on: at a given bedtime, a higher heart rate before bed goes with more sleep, not less (p = 0.049).
- Normal bedtime is a 60-day average and lags when a schedule shifts, by as much as 47 minutes during my summer drift.
- The site treats a workout as coming before the rest of the day's stress, steps, and naps. That is true of my mornings; for someone who trains in the afternoon, it is not.
- The day's counting stops three hours before normal bedtime, so an evening workout is not counted at all.
- The site needs about two months of data before any row appears, and every result here comes from a single export: mine.

### Of the data

- The ring measures stress only when the wearer is awake and still, so a day at a desk yields more readings than a day on my feet, whatever my state of mind. The readings also more than doubled over the year, from about 50 a day in January to about 115 by July, which is why the site uses their share and never their count.
- Oura derives daytime stress partly from heart rate and HRV, so a link between daytime stress and overnight HRV is likely one physiological state carrying over, not one thing causing another.
- Oura assigned no sleep score to 8 of my 269 nights, and all 8 are among my 12 shortest: exactly the nights that matter most.

## Extensions

### Of the analysis

- **Oura's API in place of the export:** live data, and no week-long wait.
- **More people's data,** to test the site and to see whether its minimums hold beyond my own export.
- **Tags as factors.** I designed this and left it out: any tag used in at least ten separate stretches would become its own yes/no row, with an option at upload to leave tags out entirely. None of my own tags recurs often enough to earn a row.
- **A page that needs no question,** listing whatever stands out across all ten measures at once, corrected for chance across every test together.
- **Workouts after the day's cutoff,** and workout intensity for people without a watch.

### Of the data

- **What the ring cannot see:** meal timing above all, then caffeine, alcohol, and light. A daily log, or Oura's own tags, would let the site test them like any other factor.
- **How I actually feel.** Nothing in the export records it, and a daily rating would give Downstream something better to predict than naps and step counts.

## Reproducing the results

**Online:** https://oura-explorer.streamlit.app opens on my data. Click **Upload your export** to use your own.

**On your own machine,** with Python 3.12 or later:

```
git clone https://github.com/ChrstphrFrmn/oura-explorer.git
cd oura-explorer
pip install -r requirements.txt
streamlit run app.py
```

The site opens on the files in `demo-data/` and shows the results reported above. There is one entry point and no separate cleaning step: the SQL rebuilds everything from the raw files each time the site starts, and the simulations are seeded, so the same nights always produce the same numbers. `pytest` runs the tests, which include a smaller version of the noise test. The original noise and drift simulations were one-off development runs and are not in the repo.
