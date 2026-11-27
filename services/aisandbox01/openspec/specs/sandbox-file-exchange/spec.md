# sandbox-file-exchange Specification

## Purpose

Moves files between sandboxes only through explicit, operator-approved transfers, so no sandbox ever gains read or write access to another sandbox's workspace.

## Requirements

### Requirement: Transfer requests start pending
A client SHALL be able to request a transfer of one file from a source sandbox workspace path to a target sandbox. The manager SHALL record the request as `pending` and SHALL NOT copy any data until it is approved.

#### Scenario: Request creates a pending transfer
- **WHEN** a client requests transfer of `report.md` from SB2 to SB1
- **THEN** the manager returns a transfer ID with status `pending`, nothing is written in SB1, and the request is audited

#### Scenario: Invalid transfer is rejected at request time
- **WHEN** a client requests a transfer naming an unknown sandbox, the same source and target, or a source path outside `/workspace`
- **THEN** the manager rejects it with the corresponding error code (`unknown_sandbox`, `invalid_transfer` or `path_outside_workspace`) and creates no transfer

### Requirement: Operator approval
Only the operator CLI SHALL approve or reject a pending transfer. The client API SHALL NOT be able to approve, reject or bypass approval.

#### Scenario: Operator lists and approves
- **WHEN** the operator lists pending transfers and approves one
- **THEN** the transfer executes and its status becomes `delivered`

#### Scenario: Operator rejects
- **WHEN** the operator rejects a pending transfer
- **THEN** its status becomes `rejected` and no data is copied

#### Scenario: Client cannot approve
- **WHEN** a client attempts to change a transfer's status through the HTTP API
- **THEN** no such operation exists and the transfer remains `pending`

### Requirement: Delivery location
An approved transfer SHALL write the file to the target sandbox at `/workspace/inbox/<transfer-id>/<file-name>`. It SHALL never overwrite other paths, and the delivered bytes SHALL be identical to the source at approval time.

#### Scenario: Delivered file matches source
- **WHEN** a transfer of `data.csv` from SB3 to SB4 is approved
- **THEN** SB4 contains `/workspace/inbox/<transfer-id>/data.csv` with a SHA-256 equal to the source file's at approval time

#### Scenario: Source changed or removed before approval
- **WHEN** the source file is deleted before approval
- **THEN** approval sets status `failed` with a reason and nothing is written to the target

### Requirement: Size limit
Transfers SHALL be limited to a configured maximum file size. Larger files SHALL fail without partial delivery.

#### Scenario: Oversized file
- **WHEN** an approved transfer's source exceeds the size limit
- **THEN** the status becomes `failed` with reason `too_large` and no partial file exists in the target

### Requirement: No staged data retained after completion
The manager SHALL retain transfer data only while a delivery is in progress. After delivery, rejection or failure, no copy of the file content SHALL remain outside the source and target workspaces. Transfer records (metadata only) SHALL persist in the audit log.

#### Scenario: Staging is empty after delivery
- **WHEN** a transfer is delivered
- **THEN** the manager's staging area contains no copy of the transferred content, while the audit log retains the transfer metadata and checksum
