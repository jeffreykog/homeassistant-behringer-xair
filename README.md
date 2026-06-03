# Behringer X-Air for Home Assistant

Custom Home Assistant integration for Behringer X-Air series mixers using OSC over the local network.

## Supported Mixers

- Behringer XR12
- Behringer XR16
- Behringer XR18

## Current Features

- Config flow setup from the Home Assistant UI
- Local discovery using the X-Air `/xinfo` OSC broadcast on UDP port `10024`
- Manual host/IP fallback for networks where broadcast discovery does not work
- Mute switches for standard numbered `/ch/NN` input channel strips

The first release exposes input mute state only. More X-Air controls can be added later through the shared OSC client, coordinator, and entity-description layer.

## Installation With HACS

1. In HACS, add this repository as a custom repository.
2. Select category `Integration`.
3. Install `Behringer X-Air`.
4. Restart Home Assistant.
5. Go to **Settings > Devices & services > Add integration** and search for **Behringer X-Air**.

## Setup

During setup, the integration scans the local network for X-Air mixers. If your mixer is on another VLAN, behind a routed network, or broadcast traffic is blocked, enter the mixer host/IP manually.

## Entity Behavior

Each standard `/ch/NN` input channel strip is exposed as a mute switch named like `Input 1 Mute`. For XR18, this first version exposes the 16 standard channel strips; model-specific extra inputs can be added later with their own OSC mappings.

X-Air OSC uses `/ch/NN/mix/on`, where:

- `1` means the channel is on/unmuted
- `0` means the channel is off/muted

Home Assistant switch state is mapped in mute terms:

- switch on means muted
- switch off means unmuted

## Notes

This integration communicates locally with the mixer via UDP OSC. It does not use Behringer cloud services.
