// Rocket Yard — G-158: the fight with a hooked fish, as plain rules. The server runs them and decides; the angler's own machine runs
// the same ones ahead of it, so that his line answers at once. No world, no actors: the test plays them with bots.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "FishFight.generated.h"

UENUM(BlueprintType)
enum class EFishPhase : uint8
{
	Rest,   // it swims along: reel, slowly
	Tell,   // the line cuts to the side it will run to
	Run,    // it runs: hold the rod the other way, do not reel
	Slack,  // worn out: reel fast, nothing can happen
	Shore,  // it thrashes at the edge: heave it out
	Done
};

UENUM(BlueprintType)
enum class EFishRun : uint8
{
	None,
	Left,   // seen from the angler
	Right,
	Deep
};

enum class EFishEnd : uint8
{
	None,
	Landed,
	Snapped,
	GotOff
};

/** One kind of catch: DT_FishFight, row = the name in ESeaCatchType. Whole = 1 everywhere, times in seconds.
 *  G-177: a quarter to a third shorter than before, in the same order (FishFightTest has the old numbers) */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FFishFightRow : public FTableRowBase
{
	GENERATED_BODY()

	/** How hard it pulls: tightens the line, takes line out */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") float Pull = 0.85f;
	/** Held the other way so long, it is worn out; held any other way it loses only this share of that */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") float TireSeconds = 2.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") float TireLeak = 0.08f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") float TellSeconds = 0.35f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") float RunMin = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") float RunMax = 1.8f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") float RestMin = 0.7f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") float RestMax = 1.2f;
	/** This share of its runs goes deep */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") float DeepShare = 0.3f;
	/** Worn out it hangs on the line so long, then wakes with this much strength */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") float SlackSeconds = 2.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") float WakeStrength = 0.4f;

	/** The line, per second: tighter when he reels in a run, less so (by RiseEased) with the rod held against it; looser when he lets go */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Line") float TensionRise = 1.1f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Line") float RiseEased = 0.6f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Line") float TensionFall = 0.32f;

	/** The way in, per second of reeling: in a rest, in a run held against it, worn out; and what a run left alone takes back */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Line") float ReelRest = 0.1f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Line") float ReelRun = 0.04f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Line") float ReelSlack = 0.34f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Line") float RunOut = 0.05f;

	/** So many degrees to the other side hold it fully; for a deep run the look goes up from DeepFrom by DeepDegrees */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rod") float CounterDegrees = 25.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rod") float DeepFrom = -6.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rod") float DeepDegrees = 16.f;

	/** At the edge: so long until it gets off (0: it comes out by itself), a look up by so many degrees at once or the button so long heaves it out */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Shore") float ShoreSeconds = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Shore") float HeaveDegrees = 12.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Shore") float HoldSeconds = 1.2f;

	/** Not reeled for so long, or fought for so long, it gets off the hook */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") float IdleSeconds = 20.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") float FightSeconds = 120.f;

	/** Before the bite: how long it takes, and the chance of each of up to two nibbles */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Bite") float BiteMin = 2.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Bite") float BiteMax = 4.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Bite") float NibbleChance = 0.55f;

	/** G-177: junk. It does not fight: it stays in Rest and comes straight in as long as the button is held, ReelRest a second, to the very
	 *  shore. Nothing to lean against, no line that tears; only one nobody reels for IdleSeconds is lost */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fish") bool bStraightReel = false;

	/** Catch: ESeaCatchType */
	static const FFishFightRow& For(int32 Catch);
	/** The same numbers without the table */
	static const FFishFightRow& Built(int32 Catch);
	static FName RowName(int32 Catch);
};

/** What the rod adds; 1 = a first-level rod (DT_ToolUpgrades through AFishingBobber) */
struct FFishRod
{
	float Reel = 1.f;   // reels so much faster
	float Line = 1.f;   // the line takes so much more
	float Angle = 1.f;  // so much less of a turn holds the fish
};

/** What the angler does */
struct FFishHands
{
	bool bHeld = false;
	/** His look: degrees to the right of the line, and up from level */
	float Yaw = 0.f;
	float Pitch = 0.f;
};

/** The fight as it goes over the network */
USTRUCT()
struct ROCKETYARD_API FFishFightState
{
	GENERATED_BODY()

	UPROPERTY() EFishPhase Phase = EFishPhase::Done;
	UPROPERTY() EFishRun Run = EFishRun::None;
	/** Goes up with every phase: the same phase twice is still a new one */
	UPROPERTY() uint8 Serial = 0;
	UPROPERTY() uint8 Strength = 255;
	UPROPERTY() uint8 Tension = 0;
	UPROPERTY() uint16 Progress = 0;
};

/** The wait before a bite: up to two small dips, then the real one */
struct ROCKETYARD_API FFishBitePlan
{
	float BiteAt = 4.f;
	int32 Nibbles = 0;
	float NibbleAt[2] = { 0.f, 0.f };
	/** A small dip lasts so long; striking in it scares the fish */
	static constexpr float NibbleSeconds = 0.55f;

	void Roll(const FFishFightRow& Row, FRandomStream& Dice);
	/** The nibble going on at this time (0 = none, 1, 2); Slack: still counted so long after its end */
	int32 NibbleOn(float Time, float Slack = 0.f) const;
};

class ROCKETYARD_API FFishFight
{
public:
	/** Always the same step, whatever the frame rate */
	static constexpr float StepSeconds = 1.f / 60.f;

	/** The one that decides (the server) */
	void Start(const FFishFightRow& InRow, const FFishRod& InRod, int32 Seed);
	/** A copy that runs along: phases and the end come from the server through Follow */
	void StartFollowing(const FFishFightRow& InRow, const FFishRod& InRod);

	/** Lag: a far angler answers what he saw so many seconds ago, and is judged by that */
	void Step(float Seconds, const FFishHands& Hands, float Lag = 0.f);

	/** The copy: the server's word. Delay: so long ago this machine was where that word is about */
	void Follow(const FFishFightState& Server, float Delay);

	/** A test wants this run for so long (server) */
	void Force(EFishRun InRun, float Seconds);

	/** G-197, the one that decides: the fish has come to dry land or to the planks, nothing is left to fight about */
	void Land();

	FFishFightState GetState() const;
	EFishPhase GetPhase() const { return Phase; }
	EFishRun GetRun() const { return Run; }
	EFishEnd GetEnd() const { return End; }
	uint8 GetSerial() const { return Serial; }
	float GetPhaseSeconds() const { return PhaseSeconds; }
	float GetSeconds() const { return Now * StepSeconds; }
	const FFishFightRow& GetRow() const { return Row; }

	/** 0..1 each; a copy shows the server's corrections little by little */
	float GetStrength() const { return FMath::Clamp(True.Strength + Off.Strength, 0.f, 1.f); }
	float GetTension() const { return FMath::Clamp(True.Tension + Off.Tension, 0.f, 1.f); }
	float GetProgress() const { return FMath::Clamp(True.Progress + Off.Progress, 0.f, 1.f); }
	/** How well the rod is held against the run now, 0..1 (1 when it does not run) */
	float GetCounter() const { return Counter; }
	/** The highest tension so far */
	float GetWorstTension() const { return Worst; }
	/** Where it swims: -1 (left) .. 1 (right) of its way in, and how deep 0..1 */
	float GetSide() const { return Side; }
	float GetDepth() const { return Depth; }
	/** How hard it pulls to the side now, -1..1: comes and goes within a third of a second */
	float GetPull() const { return Pull; }
	/** At the edge: the time used up, and how far the held button has lifted it, 0..1 */
	float GetShoreUsed() const;
	float GetLift() const;

	/** The rule itself: how well these hands hold this run, 0..1 */
	static float CounterOf(EFishRun InRun, const FFishHands& Hands, const FFishFightRow& InRow, const FFishRod& InRod);

private:
	struct FLine
	{
		float Strength = 1.f;
		float Tension = 0.f;
		float Progress = 0.f;
	};
	struct FSeen
	{
		EFishPhase Phase = EFishPhase::Rest;
		EFishRun Run = EFishRun::None;
	};
	static constexpr int32 Kept = 64; // a good second of the past

	void Reset(const FFishFightRow& InRow, const FFishRod& InRod);
	void StepOnce(const FFishHands& Hands, int32 LagSteps);
	void StepLine(const FFishHands& Hands, const FSeen& Judged);
	/** G-177: the line of a thing that does not fight (bStraightReel) */
	void StepStraight(const FFishHands& Hands);
	void StepShore(const FFishHands& Hands, float LagSeconds);
	void StepPhases(const FFishHands& Hands);
	void StepSwim();
	void Enter(EFishPhase NewPhase, float Seconds, EFishRun NewRun = EFishRun::None);
	void Finish(EFishEnd How);

	FFishFightRow Row;
	FFishRod Rod;
	FRandomStream Dice;
	bool bLeads = false;

	EFishPhase Phase = EFishPhase::Done;
	EFishRun Run = EFishRun::None;
	EFishEnd End = EFishEnd::None;
	uint8 Serial = 0;
	float PhaseSeconds = 0.f;
	float PhaseLeft = 0.f;
	float Idle = 0.f;
	float Carry = 0.f;
	int32 Now = 0;

	FLine True;  // the rules work on this one
	FLine Off;   // a copy: what is not shown yet of the server's corrections
	FLine Past[Kept];
	FSeen SeenPast[Kept];
	float Pitches[Kept] = {};

	float Counter = 1.f;
	float Worst = 0.f;
	float Side = 0.f;
	float Depth = 0.f;
	float Pull = 0.f;
	float ShoreHeld = 0.f;
	int32 ShoreSteps = 0;
};
