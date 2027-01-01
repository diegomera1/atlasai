# Deployment guide

## Release window

Regular production releases start on Tuesdays and Thursdays between 13:00 and 15:00 UTC. A release coordinator must be available during that window.

## Rollback ownership

The release coordinator can initiate rollback when the monitored error rate exceeds two percent for five consecutive minutes. Record the change in the release log.

## Feature rollout

Start a new feature with a five percent pilot group. Expand the group only after reviewing the first 24 hours of metrics.
