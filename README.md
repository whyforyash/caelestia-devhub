# DevHub for Caelestia

Check your GitHub contributions, open a repository, or pick up a pull request without leaving the [Caelestia](https://github.com/caelestia-dots/shell) dashboard.

![DevHub between Notes and Performance, with a contribution calendar on the left and recent repositories on the right](preview.png)

*Preview rendered in Quickshell with sample activity. DevHub follows your Caelestia colours and fonts.*

## What you can do

- **Explore a year of contributions.** Switch between two 26-week views. Hover over a day to see its date and count.
- **Track your activity.** See contributions over the last seven days, your current streak, and how many of the last 30 days were active.
- **Jump back into a project.** Switch between public repos, issues and pull requests. Click an entry to open it on GitHub.
- **Use the dashboard offline.** After the first successful sync, DevHub keeps the last snapshot and shows when it was saved.

## Install

DevHub is an unofficial add-on for the Hyprland version of Caelestia. It inserts a tab before **Performance** and works with the optional Notes tab.

You need Python 3.10 or newer, [GitHub CLI](https://cli.github.com/) and a **user copy** of the shell at `~/.config/quickshell/caelestia`. The installer respects `XDG_CONFIG_HOME`. It leaves system files under `/etc` alone. Run it as your normal desktop user, without sudo.

```sh
git clone https://github.com/whyforyash/caelestia-devhub.git
cd caelestia-devhub
python3 . check
```

If the check passes, make sure GitHub CLI is signed in. Run `gh auth login --hostname github.com` if needed. Save any unfinished dashboard edits before restarting the shell.

```sh
python3 . install --restart
```

Open the top drawer and select **DevHub**. To defer the restart until your next login, leave out `--restart`.

### Updating from the first release

Run the install command from a fresh checkout or after `git pull --ff-only`. The installer recognizes the two original module files and upgrades them in place. If you edited either file, it stops before writing anything. You can keep using your current copy while you review the changes.

## How it works

[DevHub.qml](DevHub.qml) lays out the calendar, activity list and three metric cards. [GitHubFeed.qml](GitHubFeed.qml) handles refreshes and runs [devhub.py](devhub.py) when the tab opens. The helper makes a read-only GraphQL query using your GitHub CLI session. DevHub doesn’t store GitHub credentials.

The lists show up to 20 public entries each. The issue and pull request lists filter the 30 most recently updated items in each category. Nonpublic titles are filtered out before display and caching. Contribution counts follow GitHub's calendar and can include private activity visible to the signed-in account.

The calendar counts more than commits. Issues, reviews and pull requests can count too. If today is still empty, the displayed streak runs through yesterday. The streak is limited to the history returned by GitHub.

The tab reuses a snapshot for ten minutes and checks for updates while open. Click the refresh arrow to fetch immediately, especially after switching accounts. To clear saved activity, close the drawer and remove `~/.cache/caelestia-devhub/snapshot.json`.

## Uninstall

Run this from the cloned folder.

```sh
python3 . uninstall --restart
```

The installer backs up the dashboard under `~/.local/state/caelestia-devhub/` before editing it. The uninstaller removes the two marked blocks, the unmodified module files and the cached snapshot. It preserves unrelated edits and backups. XDG cache and state directories take precedence over the default paths.

## Compatibility and tests

The installer targets the Caelestia 2.6.0 dashboard layout. It stops if it cannot identify the expected insertion points. After a shell update, run the compatibility check again before reinstalling.

```sh
python3 test_devhub.py -v
```

The offline tests cover partial calendar weeks, streaks, public activity filtering, caching, error handling, repeated installs and rollback. They use temporary directories and leave your live dashboard alone.

Run `python3 check_live.py` to test your signed-in GitHub account with a temporary cache. The script prints the result without showing account data. The manual **Check DevHub** workflow runs the same checks against the repository owner’s public activity using GitHub’s read-only job token.

### Where to make changes

| If you want to change | Start here |
| --- | --- |
| Calendar cells, date labels and hover details | [ContributionCalendar.qml](ContributionCalendar.qml) |
| Repos, issues and pull requests | [ActivityList.qml](ActivityList.qml) and [ActivityRow.qml](ActivityRow.qml) |
| The three summary cards | [MetricCard.qml](MetricCard.qml) |
| Shared buttons, icons and text styles | [HubUi.qml](HubUi.qml) |
| Contribution counts and the offline cache | [devhub.py](devhub.py) |
| Dashboard registration and safe removal | [installer.py](installer.py) |

The [qmldir](qmldir) file lists the components Quickshell loads. The installer uses the same list to decide which QML files to copy.
