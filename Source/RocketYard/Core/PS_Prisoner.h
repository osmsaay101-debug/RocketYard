#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerState.h"
#include "Core/RYAvatarTypes.h"
#include "Core/RY_PersistTypes.h"
#include "PS_Prisoner.generated.h"

class UCOMP_PrisonerStash;

/**
 * F6-01: the prisoner as a player, not as a body. The money, both bags, and the chest number belong
 * here and outlive the pawn: when the player leaves, the game mode keeps this record (by Steam id) and gives it back
 * when they join again. While a pawn is possessed its stash component is the live copy that the gameplay code uses.
 */
UCLASS()
class ROCKETYARD_API APS_Prisoner : public APlayerState
{
	GENERATED_BODY()

public:
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void CopyProperties(APlayerState* PlayerState) override;
	virtual void OverrideWith(APlayerState* PlayerState) override;

	/** The 4-digit number on the chest card, picked once and kept on rejoin */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Player")
	int32 PrisonerNumber = 0;

	/** G-173: what he did in this match, for the table at the end; the server counts (RYStats::Add) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Player")
	FRYMatchStats Stats;

	/** G-310: he has read the letter in his cell and can pick its lock from now on; kept on rejoin and in the save */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Player")
	bool bKnowsLocks = false;

	/** G-286 (server): his cell in the dorm, 1..8; kept on rejoin */
	int32 CellNumber = 0;

	/** G-50 (server): which of the prisoner bodies this player has; picked once and kept on rejoin (the pawn replicates it) */
	int32 LookIndex = -1;

	/** G-67 (server): the look was settled for this session; a look from the save or an earlier visit is looked at once more first */
	bool bLookSettled = false;

	/** G-161 (server): the look the player made in the main menu, already cleaned; the pawn wears and replicates it. Not kept for a rejoin: every client brings its own */
	FRYAvatar Avatar;

	/** Server: who this player is across reconnects (Steam id, else the player name) */
	FString GetPlayerKey() const;

	/** Server: true when the online id is stable across launches (Steam) */
	bool HasStableOnlineId() const;

	/** Server: the record; when bRecordPending it has not been put on a pawn yet */
	const FRYPrisonerRecord& GetRecord() const { return Record; }
	bool IsRecordPending() const { return bRecordPending; }

	/** Server: a record (from an earlier visit or the save) to put on the next pawn */
	void SetPendingRecord(const FRYPrisonerRecord& InRecord);

	/** Server: copies the live stash into the record (the pawn is leaving) */
	void CaptureFromStash(const UCOMP_PrisonerStash* Stash);

	/** Server: puts a pending record on the stash of the newly possessed pawn; false when nothing was pending */
	bool ApplyPendingRecord(UCOMP_PrisonerStash* Stash);

	/** Server: the record now, from the live stash when there is a pawn (for the save and for logout) */
	FRYPrisonerRecord BuildRecord(const UCOMP_PrisonerStash* LiveStash) const;

	int32 JoinSlot = -1;

	/** G-175, server: he is back on a new connection and has his record there; what is still here is the broken one */
	bool bSuperseded = false;

	/** G-175, server: the time in the cell that waits for him; taking it ends it */
	void SetSolitaryLeft(float Seconds) { Record.SolitaryLeft = Seconds; }
	float TakeSolitaryLeft() { const float Seconds = Record.SolitaryLeft; Record.SolitaryLeft = 0.f; return Seconds; }

private:
	UPROPERTY()
	FRYPrisonerRecord Record;

	bool bRecordPending = false;
};
