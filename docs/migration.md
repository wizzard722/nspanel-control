# Moving from the blueprint to the integration

This guide moves panels from the NSPanel Easy blueprint automations to the integration, and cleans up
afterwards. Nothing changes in the panels' ESPHome firmware. You can go back at any time (see the end).

## 1. Before you start

- Update every panel to the NSPanel Easy release the integration supports (see *Supported devices* in the
  README; the NSPanels page shows an orange update icon for older firmware).
- Make a Home Assistant backup.
- Leave the blueprint automations on for now.

## 2. Install and add the panels

1. Install **NSPanel Control** from the Marketplace (see the [README](../README.md#installation)) and restart Home Assistant.
2. Each panel is found automatically (Settings → Devices & services → *Discovered*). Add it; *New profile* is
   selected with the panel's name. You can also pick an existing profile or start from a ready-made one later.

## 3. Take over the blueprint settings

1. Open **NSPanels → General → Take over from the blueprint**.
2. Select the automations, keep **Give the panels their profile** and tick **Turn off the automations**, so the
   panels are not driven twice. Panels with identical settings share one profile.
3. Look at the list of inputs that were not taken over per automation (there should be none left).

## 4. Check each panel

For each panel, on the NSPanels page:

- The live preview and *Now on panel* look like the real screen (home page, button pages, entity pages,
  climate, weather, utilities, QR code).
- Press **Send settings again** and check the real panel: buttons switch, hardware buttons and relays work,
  swiping reaches every button page, the climate chip and page behave, the screensaver wakes up.
- **Diagnostics** shows no failed actions.

A panel that misbehaves can go back to its automation: turn the automation on and remove the panel from the
integration (or export it, see below).

## 5. Clean up

Once all panels work for a few days:

1. Delete the turned-off blueprint automations (Settings → Automations).
2. Keep the blueprint file under `blueprints/automation/` if you want a way back without downloading it again;
   otherwise delete it in Settings → Automations → Blueprints.
3. Remove helpers you only made for the blueprint, if any.
4. Download a backup on **NSPanels → General → Download backup** and keep it with your other backups.

## Going back to the blueprint

**NSPanels → General → Export as blueprint automations** writes one blueprint automation per panel with all
its settings, reusing the id and name of the automation it was taken over from. Paste the YAML into
`automations.yaml` (replacing those automations), reload automations, remove the panel from the integration,
then turn the automation on.
