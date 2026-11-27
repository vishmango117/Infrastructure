# Spec Delta

## Purpose

Defines an opt-in console password for the `administrator` account: Baseline generates a strong random password, keeps it stable, never commits it, leaves SSH password login off, and the export script records it in the private vault Masterlist.

## ADDED Requirements

### Requirement: Baseline generates a strong random console password on request
When a guest opts in, Baseline SHALL set a random `administrator` password of at least 32 characters. The default SHALL be off, so no existing guest changes.

#### Scenario: Opted-in guest gets a password
- **WHEN** Baseline runs on a guest that opted in
- **THEN** `administrator` can log in at the Proxmox console with a generated password of at least 32 characters

#### Scenario: Guests that did not opt in are unchanged
- **WHEN** Baseline runs on a guest that did not opt in
- **THEN** its `administrator` password state does not change

### Requirement: The password is stable across runs and kept off the repository
The generated password SHALL be stored on the controller in a gitignored file, one file per guest, readable by its owner only. A rerun SHALL keep the same password and report no change. Deleting the file and running again SHALL rotate it.

#### Scenario: Rerun keeps the password
- **WHEN** Baseline runs twice on the same guest
- **THEN** the second run reports no changed task and the stored password is unchanged

#### Scenario: Rotation is deliberate
- **WHEN** the owner deletes the guest's password file and runs Baseline
- **THEN** a new password is set and stored

#### Scenario: No password in committed files
- **WHEN** the repository is scanned for secrets
- **THEN** no generated password appears, and the credentials directory is ignored by git

### Requirement: SSH password login stays off
Setting a console password SHALL NOT enable SSH password login. Key-only SSH SHALL remain in force.

#### Scenario: SSH refuses the password
- **WHEN** a client tries to log in over SSH with the generated password
- **THEN** SSH refuses it and offers only key authentication

### Requirement: The vault Masterlist records the password
The export script SHALL write each generated console password into the vault note `Deployed/Current-Deployment.md`, with the guest name, the username `administrator`, and the source file. It SHALL keep refusing to write inside the repository and SHALL write nothing when Proxmox is unreachable.

#### Scenario: Password appears in the Masterlist
- **WHEN** the export runs after a guest's password file exists
- **THEN** `Current-Deployment.md` lists that guest, `administrator` and the password

#### Scenario: Guest without a file is not listed
- **WHEN** a guest has no password file on the machine that runs the export
- **THEN** the note does not list that guest and no other row changes

#### Scenario: Export stays private
- **WHEN** the export target is inside the repository
- **THEN** the script refuses and writes nothing
