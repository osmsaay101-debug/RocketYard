// Rocket Yard - G-15: a station worked with the hands in the world (rocket bolts and seam, a cell lock, a pan, a dice
// table, a bellows...). The player stands at it in a "tactile session": the mouse looks and aims, the left button
// works, the right button is the second hand, [E] or [Esc] steps back. The client only sends what was pressed;
// the server judges with its own view of the player (camera position + control rotation) and its own clock.
#pragma once

#include "CoreMinimal.h"
#include "Tactile/RYTaskRules.h"
#include "UObject/Interface.h"
#include "RYTactileStation.generated.h"

class ACH_Prisoner;
class APC_PrisonerController;
struct FKey;

/** What the player did with the hands */
UENUM(BlueprintType)
enum class ERYTactileAction : uint8
{
	Press,       // left button down
	Release,     // left button up
	AltPress,    // right button down
	AltRelease,  // right button up
	Cancel       // [E] / [Esc] / walked off
};

/** Why a session ended */
UENUM(BlueprintType)
enum class ERYTactileEndReason : uint8
{
	Finished,    // the station finished the work
	Cancelled,   // the player stepped back
	TooFar,      // walked off, by the server's measure
	Interrupted  // tased, the station went away, another session began
};

/** Where the player looks: the camera position and direction, the server's own view of it on the server */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYTactileAim
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile")
	FVector ViewLoc = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile")
	FVector ViewDir = FVector::ForwardVector;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile")
	FRotator ViewRot = FRotator::ZeroRotator;

	/** How far point P lies from the view ray (cm); a huge number if P is behind the camera or beyond MaxRange */
	float DistanceToRay(const FVector& P, float MaxRange = 600.f) const
	{
		const FVector ToP = P - ViewLoc;
		const float Along = FVector::DotProduct(ToP, ViewDir);
		if (Along < 0.f || Along > MaxRange)
		{
			return 1.0e7f;
		}
		return (ToP - ViewDir * Along).Size();
	}

	/** The point on the view ray closest to P */
	FVector ClosestPointTo(const FVector& P) const
	{
		return ViewLoc + ViewDir * FMath::Max(0.f, FVector::DotProduct(P - ViewLoc, ViewDir));
	}

	/** Where the ray meets the plane through PlanePoint with PlaneNormal; false if parallel or behind */
	bool HitPlane(const FVector& PlanePoint, const FVector& PlaneNormal, FVector& OutHit) const
	{
		const float Denom = FVector::DotProduct(ViewDir, PlaneNormal);
		if (FMath::Abs(Denom) < 1.0e-4f)
		{
			return false;
		}
		const float T = FVector::DotProduct(PlanePoint - ViewLoc, PlaneNormal) / Denom;
		if (T < 0.f)
		{
			return false;
		}
		OutHit = ViewLoc + ViewDir * T;
		return true;
	}
};

// ---- G-18: what the mini-game HUD shows while a station is worked ----

/** G-139: how much of the screen's own displays stays while a station is worked */
UENUM(BlueprintType)
enum class ERYStationScreen : uint8
{
	Whole,
	/** he plays for money: what he has stays */
	Money,
	Nothing
};

/** How a line or meter should read: neutral, good (green), warning (amber), bad (red) */
UENUM(BlueprintType)
enum class ERYTactileHudTone : uint8
{
	Neutral,
	Good,
	Warn,
	Bad
};

/** G-293: the mouse as every panel writes it; in sentences it is "[SOL TIK]" */
namespace RYMouse
{
	inline FText Left() { return INVTEXT("SOL TIK"); }
	inline FText Right() { return INVTEXT("SAĞ TIK"); }
	inline FText Move() { return INVTEXT("FARE"); }
	inline FText Wheel() { return INVTEXT("TEKERLEK"); }
}

/** One control under the crosshair: a key cap ("E", "ESC", "W/S", or one of RYMouse) and what it does */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYTactileHudControl
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FText Key;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FText Action;
	/** Lit while this control is the one to use now (e.g. "hold RMB" before the pick can move) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") bool bHighlight = false;

	FRYTactileHudControl() {}
	FRYTactileHudControl(const FText& InKey, const FText& InAction, bool bInHighlight = false)
		: Key(InKey), Action(InAction), bHighlight(bInHighlight) {}
};

/** A bar: heat, tension, pressure, grip, doneness... Value 0..1; an optional sweet zone [ZoneMin, ZoneMax] */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYTactileHudMeter
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FText Label;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") float Value = 0.f;
	/** The good band on the bar (both < 0: none) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") float ZoneMin = -1.f;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") float ZoneMax = -1.f;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") ERYTactileHudTone Tone = ERYTactileHudTone::Neutral;
	/** Short value text at the bar's end ("72%", "3/4", "2.1 bar"); empty: percent */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FText ValueText;
};

/** G-220: which part of the mouse the sign beside the hands shows */
UENUM(BlueprintType)
enum class ERYMouseSign : uint8
{
	None,
	/** move it (HintArrow says where to) */
	Move,
	Left,
	Right
};

/** Everything the HUD draws for one station; filled on the owning client from replicated / local state only */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYTactileHudState
{
	GENERATED_BODY()

	/** "ROKET - KAYNAK", "KILIT", "BILEK GURESI"... */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FText Title;
	/** Optional second line: the step or the goal ("Dikisi soldan saga izle") */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FText Subtitle;
	/** What is happening right now ("Ark kesildi!", "Pim oturdu", "Mukemmel!") */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FText Status;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") ERYTactileHudTone StatusTone = ERYTactileHudTone::Neutral;
	/** Overall progress 0..1 of this job (< 0: hidden) and its short text ("2/4 pim") */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") float Progress = -1.f;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FText ProgressText;
	/** Up to 3 bars */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") TArray<FRYTactileHudMeter> Meters;
	/** The controls, in the order they are used */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") TArray<FRYTactileHudControl> Controls;
	/** Draw the panel at the right edge of the screen instead of bottom centre: for stations whose action fills the
	 *  lower middle of the first-person view (the hands on the arm wrestling table) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") bool bPanelAside = false;
	/** G-128: with bPanelAside, how far down the right edge its middle is (0 top, 1 bottom) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") float AsideHeight = 0.6f;
	/** G-154: how much is done as marks scratched on the wall (|||| with a stroke through the fifth): 3 of 7. Used instead of Progress wherever
	 *  the work has pieces that can be counted; TallyOf 0: none */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") int32 TallyDone = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") int32 TallyOf = 0;
	/** G-120: only a thin line with the status and the controls: the work itself is seen close up */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") bool bThin = false;
	/** G-231: a single low strip that lies on the lower edge of the screen: marks, status and keys side by side. For work that needs the whole
	 *  picture (the rocket's parts); title, bars and info are left out */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") bool bEdgeStrip = false;
	/** G-174: how far above the lower edge of the screen the line lies, for stations that hide the hotbar (< 0: above the hotbar, as everybody else) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") float BottomOffset = -1.f;
	/** G-174: written after the status without making it pop: a clock that runs ("18 sn") */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FText StatusTail;
	/** G-174: the key that shows more or less, small and pale after the controls (no key: none) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FRYTactileHudControl Info;
	/** G-174: a short note stuck to a thing in the world, its lower edge over TagAt (empty: none) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FText Tag;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") ERYTactileHudTone TagTone = ERYTactileHudTone::Neutral;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FVector TagAt = FVector::ZeroVector;
	/** G-220: no panel at all, only signs beside the hands: the mouse, an arrow the way it is to be moved, a ring that fills, and at most
	 *  a word or two. Everything else of this state is then left out */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") bool bSigns = false;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") ERYMouseSign MouseSign = ERYMouseSign::None;
	/** Right and up are positive; zero: no arrow */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FVector2D HintArrow = FVector2D::ZeroVector;
	/** 0..1 round the mouse (< 0: none) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") float SignRing = -1.f;
	/** The sign beats: now */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") bool bSignNow = false;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FText SignWord;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") ERYTactileHudTone SignTone = ERYTactileHudTone::Neutral;
	/** G-223: the ring lies round this place in the world, mouse and word beside it */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") bool bSignAt = false;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Tactile") FVector SignAt = FVector::ZeroVector;
};

UINTERFACE(MinimalAPI, meta = (CannotImplementInterfaceInBlueprint))
class URYTactileStation : public UInterface
{
	GENERATED_BODY()
};

class ROCKETYARD_API IRYTactileStation
{
	GENERATED_BODY()

public:
	/** Server: an input from a player in this station's session. Owner, range and rate are already checked. */
	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) {}

	/** G-08, server: the player chose one of the things only he sees (a card of his hand: URYTactileComponent::LocalSendChoice).
	 *  Owner, range and rate are already checked; whether he has it and may use it now is the station's own check. */
	virtual void TactileServerChoice(APC_PrisonerController* PC, int32 Choice) {}

	/** G-109, server: several of them at once in an order of his (the groups he lays on the okey table: URYTactileComponent::LocalSendLayout).
	 *  Owner, range, rate and size (LayoutMax) are already checked; the numbers themselves are a client's and mean nothing yet. */
	virtual void TactileServerLayout(APC_PrisonerController* PC, const TArray<uint8>& Layout) {}

	/** Server: the session of PC ended (finished, cancelled, walked off, tased...) */
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) {}

	/** Owning client: cosmetics only (held prop, aim highlight, local sound). Never decides a result. */
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) {}
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) {}
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) {}
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) {}

	/** How far from TactileAnchor the player may stand (server measure) */
	virtual float TactileRange() const { return 450.f; }

	/** The point the range is measured from (default: the station actor's location) */
	virtual FVector TactileAnchor() const;

	/** Whether walking is switched off while working (aim with the mouse only) */
	virtual bool TactileLocksMovement() const { return true; }

	/** G-09: the tool in his hands is lowered out of view while he works here (a game table: he needs to see it) */
	virtual bool TactilePutsToolAway() const { return false; }

	/** G-205: [E] works like the left button here instead of stepping back ([Esc] still does) */
	virtual bool TactileUseKeyWorks() const { return false; }

	/** G-168: his headlamp is off while he is here and comes back when he leaves (UCOMP_PrisonerTools::ServerRefreshLamp). A game: from
	 *  this near the beam glares on cards, cloth and print */
	virtual bool TactileDarkensLamp() const { return false; }

	/** One line under the crosshair while working, e.g. "[LMB] Sik  [E] Birak" */
	virtual FText TactileHint() const { return FText::GetEmpty(); }

	/** G-18, owning client: what the mini-game HUD shows for Local working this station. Read replicated or local
	 *  state only (never decides anything). False: the HUD shows only the title from GetName and TactileHint. */
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const { return false; }

	// ---- G-22 / G-120: stations with rules that run on both machines ----
	// The server runs the same rules (FRYTaskLogic) as the player's machine and replays his inputs; only its copy decides.
	// The hand game is worked on the real thing: the component keeps the player's copy (URYTactileComponent::GetLocalTask), the station draws it in TactileLocalTick.

	/** The rules of this station's hand game (null: none) */
	virtual TSharedPtr<FRYTaskLogic> MakeHandGame() const { return nullptr; }

	/** Owning client: something happened in the player's copy of the rules (effects only) */
	virtual void HandGameEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) {}

	/** Owning client: how long the view stays after his copy ended (1 done, 2 failed), to see the lock turn */
	virtual float HandGameEnding(int32 Outcome) const { return 0.f; }

	/** Owning client: the mouse moved (X right, Y up, in the look's own units). True: the hand took it, the view stands still */
	virtual bool TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move) { return false; }

	/** G-128, owning client: the view stands still and the mouse moves a pointer over the work: a point under it. False: the crosshair, as always */
	virtual bool TactilePointer(FVector& OutAt) const { return false; }

	/** G-139, owning client: one notch of the mouse wheel, +1 away from him, -1 towards him. True: something was chosen with it */
	virtual bool TactileLocalScroll(ACH_Prisoner* Prisoner, int32 Up) { return false; }

	/** G-168, owning client: a key a game may use for itself (Space, C, R, X, left Ctrl). True: it does not do what it does elsewhere */
	virtual bool TactileLocalKey(ACH_Prisoner* Prisoner, const FKey& Key) { return false; }

	/** G-139, owning client: what stays of the screen's own displays (quota, clock, tools, bars, money) while he works here */
	virtual ERYStationScreen TactileScreen() const { return ERYStationScreen::Whole; }

	/** Server: the numbers the rules start with (the order is the game's own); sent to the player too, so no secrets */
	virtual void TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const {}

	/** Server: something happened in the server's rules (a pin set, a task done...): sounds for the others, counters */
	virtual void TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) {}

	/** Server: the rules ended (Outcome 1 done, 2 failed). Pay out or punish here and write what the result card shows
	 *  ("+45 Can"). The session ends with Finished right after this call */
	virtual void TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward) {}
};
