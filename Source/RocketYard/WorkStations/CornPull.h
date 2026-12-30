// Rocket Yard — G-159: pulling a cob off its stalk. The rules alone, without an actor: the server judges with them, his own machine
// foresees with them and RocketYard.CornPull plays them.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "CornPull.generated.h"

/** The one row ("Default") of DT_CornPull */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FCornPullRow : public FTableRowBase
{
	GENERATED_BODY()

	/** From the grip to the full pull (seconds): from here on it comes off quietly, before that it is torn off */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pull") float QuietSeconds = 0.45f;
	/** Only held, the mouse still: it comes off quietly after this long */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pull") float StillSeconds = 0.9f;
	/** Nobody is faster than this, whatever his machine says */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pull") float MinSeconds = 0.12f;
	/** So far the mouse has to pull: as many degrees as it would have turned the view */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pull") float PullDegrees = 24.f;
	/** What a move to the side is worth, against one towards him */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pull") float SideShare = 0.5f;
	/** The hand is busy: the view gives way by no more than this (degrees) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pull") float ViewGive = 4.f;
	/** How far the stalk leans over at the full pull (degrees) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pull") float LeanDegrees = 17.f;
	/** Chance of a mole after a quiet pull, and after a torn off one */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pull") float MoleQuiet = 0.2f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pull") float MoleYank = 0.4f;

	/** G-341: chance that a mole hangs on to the cob from below, never sooner after the last one than MoleWait (seconds), and how far the
	 *  cob comes (0..1 of a pull) before it is felt */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float MoleHolds = 0.22f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float MoleWait = 25.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float MoleFrom = 0.35f;
	/** Where the tug of war begins (0 = the mole has it, 1 = he has it), and so many degrees of the mouse are the whole way */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float TugStart = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float TugDegrees = 180.f;
	/** Pulling while the mole heaves: it slips through his fingers, the whole way for so many degrees */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float TugSlipDegrees = 75.f;
	/** Nobody pulls faster than this (degrees a second), whatever his machine says */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float TugRate = 70.f;
	/** The mole gets its breath back, winds up (seen and heard), heaves (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float RestMin = 0.9f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float RestMax = 1.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float WarnSeconds = 0.35f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float HeaveMin = 0.6f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float HeaveMax = 1.f;
	/** What the mole gains by itself, a second */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float RestDrift = 0.04f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float HeaveDrift = 0.16f;
	/** A friend who tickles the mole is worth this much, once a second */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") float FriendShove = 0.3f;
	/** It spits out at most so many of the things the moles took that day, and never less than so many cobs of its own */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") int32 SpitMost = 6;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tug") int32 SpitLeast = 1;

	/** The golden cob counts as so many, hangs there so long (seconds) and comes again after a while between the two */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gold") int32 GoldWorth = 4;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gold") float GoldStays = 60.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gold") float GoldWaitMin = 40.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gold") float GoldWaitMax = 90.f;
	/** Never this near to a prisoner (cm): nobody gets it for standing there */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gold") float GoldClear = 800.f;

	/** How loud the corn is round somebody who runs, walks or creeps through it (volume) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rustle") float RustleRun = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rustle") float RustleWalk = 0.35f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rustle") float RustleCrouch = 0.1f;

	static const FCornPullRow& Get();
};

/** How it ended, if it did */
enum class ERYCobPull : uint8
{
	Holding,
	Quiet,  // it is off, nobody heard it
	Yanked, // it is off, and everybody heard it
	LetGo   // the stalk springs back with the cob on it
};

/** One hand on one cob */
struct ROCKETYARD_API FRYCobPull
{
	/** InSlack: a guest's word is that much older than it says (seconds) */
	void Begin(float InSlack = 0.f);
	/** Pulled so far by now, 0..1; it never gives back */
	void Tug(float HowFar);
	/** A cob that was already pulled all the way still comes off */
	void LetGo() { bHolding = false; }
	ERYCobPull Step(const FCornPullRow& Rules, float DeltaSeconds);

	/** How far the stalk leans, 0..1: a hand that only holds on draws it over slowly */
	float GetLean(const FCornPullRow& Rules) const;

	/** What this move of the mouse is worth, 0..1 of a full pull. Down: towards him, Side: either way (degrees) */
	static float Effort(const FCornPullRow& Rules, float Down, float Side);

private:
	float Held = 0.f;
	float Far = 0.f;
	float FullAt = -1.f; // when it was pulled all the way, below 0 = not yet
	float Slack = 0.f;
	bool bHolding = true;
};

/** G-341: what the mole does at the other end */
enum class ERYTugBeat : uint8
{
	None,  // nobody hangs on
	Rest,  // it gets its breath back: now he pulls
	Warn,  // it winds up
	Heave  // it pulls: hold on, do not pull
};

enum class ERYTugEnd : uint8
{
	Going,
	Won,
	Lost
};

/** G-341: the tug of war for one cob, server */
struct ROCKETYARD_API FRYMoleTug
{
	/** It begins with a short heave: that is how he notices. InSlack: a guest sees the heave that much later (seconds) */
	void Begin(const FCornPullRow& Rules, int32 Seed, float InSlack = 0.f);
	/** So many degrees more of the mouse */
	void Pull(const FCornPullRow& Rules, float Degrees);
	void Shove(float By) { Rope += By; }
	ERYTugEnd Step(const FCornPullRow& Rules, float DeltaSeconds);

	/** 0 = the mole has it, 1 = he has it */
	float GetRope() const { return FMath::Clamp(Rope, 0.f, 1.f); }
	ERYTugBeat GetBeat() const { return Beat; }

private:
	FRandomStream Dice;
	ERYTugBeat Beat = ERYTugBeat::None;
	float Rope = 0.5f;
	float InBeat = 0.f;
	float BeatLasts = 0.f;
	float Budget = 0.f; // degrees he may still have pulled by now
	float Slack = 0.f;
};
