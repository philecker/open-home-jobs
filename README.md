# Open Home Jobs

Get notified by [Home Assistant](https://www.home-assistant.io) when there is a new job at the organizations behind it:

- [Open Home Foundation](https://jobs.ashbyhq.com/openhomefoundation), which owns and develops Home Assistant
- [Nabu Casa](https://jobs.ashbyhq.com/nabucasa), which runs Home Assistant Cloud and makes the official hardware

The integration adds a **New job posted** trigger to the automation editor. Use it to send a notification to your phone, only hear about jobs in your field or region, or let an AI task compare the description with your experience.

![The trigger in the automation editor, with a keyword](docs/trigger.png)

This is an unofficial project that is not endorsed by either organization.

<!-- ha-marketplace:exclude-start -->
## Installation

You need Home Assistant 2026.12 or later.

1. Go to **Settings > Marketplace > Add from link** and enter the address of this repository.
2. Install **Open Home Jobs** and restart Home Assistant.

To install it by hand instead, copy `custom_components/open_home_jobs` to the `custom_components` folder in your configuration folder, and restart.
<!-- ha-marketplace:exclude-end -->

## Configuration

[![Add the integration to your Home Assistant.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=open_home_jobs)

Or go to **Settings > Devices & services > Add integration** and select **Open Home Jobs**.

| Option | Description |
| --- | --- |
| Organizations | The job boards to follow. To change them later, select **Reconfigure** in the menu of the integration. |

## Trigger: New job posted

`open_home_jobs.new_job_posted` fires once for every new job. Jobs that are already open when you add the integration are not new.

All options are optional. A job has to match every option that you set, and any of the values in it.

| Option | Description |
| --- | --- |
| `organizations` | `nabucasa` or `openhomefoundation` |
| `keywords` | Words in the title, department, or team |
| `locations` | Words in any of the locations |

Keywords and locations ignore case and match from the start of a word: `develop` finds "Developer", but `UX` doesn't find "Linux".

The job is available in templates as `trigger.job`. Fields that the organization left out are empty.

| Field | Example |
| --- | --- |
| `title` | Senior UX Designer |
| `organization` | Open Home Foundation |
| `url`, `apply_url` | Links to the job and to the application form |
| `department`, `team` | Ecosystem |
| `location`, `locations` | Europe - Anywhere, and a list of all locations |
| `employment_type` | Full time |
| `workplace_type` | Remote |
| `compensation` | Summary of the salary |
| `published_at` | 2026-12-01T15:39:33.490000+00:00 |
| `description` | The full text |
| `id` | 9ab50f05-7263-45bb-880b-3305718a9a92 |

## Examples

### Blueprint

The [New Home Assistant job notification](blueprints/automation/open_home_jobs/new_job_notification.yaml) blueprint sends jobs to your phone. Tapping the notification opens the job. To use it, copy its folder to `blueprints/automation` in your configuration folder.

### Automation

Use the **Queued** mode. Every job starts a run, and the default mode skips all but the first if jobs are posted together.

```yaml
alias: New developer job
mode: queued
triggers:
  - trigger: open_home_jobs.new_job_posted
    options:
      keywords: [developer, engineer]
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: "New job at {{ trigger.job.organization }}"
      message: "{{ trigger.job.title }} · {{ trigger.job.location }}"
      data:
        url: "{{ trigger.job.url }}" # iOS
        clickAction: "{{ trigger.job.url }}" # Android
```

### Dashboard card

```yaml
type: markdown
title: Jobs at Nabu Casa
content: |
  {% for job in state_attr('sensor.nabu_casa_jobs_open_positions', 'jobs') or [] %}
  - [{{ job.title }}]({{ job.url }}) · {{ job.location }}
  {% else %}
  No open positions.
  {% endfor %}
```

## Entities

Every organization is a device with these entities:

| Entity | Description |
| --- | --- |
| Open positions | Sensor with the number of open jobs. The `jobs` attribute lists them with the same fields as the trigger, except the description. |
| New job | Event entity with the last new job. |
| Test with latest job | Button that announces the latest job again, so that you can try your automations. |

## Data updates

The job boards are checked every hour through the [public API of Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api), the recruitment system that both organizations use. You don't need an account. Jobs that are posted while Home Assistant is not running are announced after the next start.

## Known limitations

- Locations are free text, such as "Europe - Anywhere". A filter for a country only finds jobs that mention it.
- Edits to an open job are not announced. A job that was closed and is published again counts as new.
- The integration stops working for an organization that moves to another recruitment system.

## Troubleshooting

### My automation doesn't run

1. Press **Test with latest job** on the device page of the organization.
2. Open the **Traces** of the automation. If an option excluded the job, the trace shows which one, for example `locations_mismatch`.

### The entities are unavailable

The last check of that job board failed. The next one is within an hour, or select **Reload** in the menu of the integration. If it keeps failing, select **Download diagnostics** in the same menu and attach the file to an issue. It only contains public data.

## Removal

Go to **Settings > Devices & services > Open Home Jobs**, and select **Delete** in the menu. Then uninstall it in the Marketplace, or delete `custom_components/open_home_jobs`, and restart Home Assistant.

<!-- ha-marketplace:exclude-start -->
## Development

```sh
uv venv --python 3.14 && source .venv/bin/activate
uv pip install -r requirements_test.txt
pytest --cov && mypy custom_components && ruff check && ruff format --check
```

| Module | Responsibility |
| --- | --- |
| `api.py` | Reads a job board. Doesn't depend on Home Assistant. |
| `history.py` | Decides which jobs are new, across restarts. |
| `coordinator.py` | Checks a job board every hour and announces new jobs. |
| `payload.py` | Defines the fields that automations can use. Changing one is a breaking change. |
| `trigger.py`, `event.py`, `sensor.py`, `button.py` | Present the jobs in Home Assistant. |

Some decisions that are not obvious:

- **The trigger doesn't use the event entity.** It also works if the entity is disabled, can filter jobs, and can include the description, which is too long for a state attribute.
- **New jobs wait until Home Assistant has started.** Automations don't listen before that, so jobs from while it was off would be lost.
- **A job is identified by its ID, not by its date.** A date alone would miss jobs that are published late with an older date. The date only decides if a job that disappeared and came back was published again, or was missing from a faulty response.
- **Rather twice than never.** Jobs are announced first and saved a second later. If Home Assistant crashes in between, a notification is repeated and not lost.
- **One failing job board doesn't affect the other.** The setup is only retried if none of them works.

The integration follows the [Integration Quality Scale](custom_components/open_home_jobs/quality_scale.yaml) as a guide. Custom integrations don't get an official tier.
<!-- ha-marketplace:exclude-end -->

## License

[Apache License 2.0](LICENSE.md), the same as Home Assistant.
