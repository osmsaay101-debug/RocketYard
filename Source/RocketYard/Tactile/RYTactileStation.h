// Rocket Yard - G-15: a station worked with the hands in the world (rocket bolts and seam, a cell lock, a pan, a dice
// table, a bellows...). The player stands at it in a "tactile session": the mouse looks and aims, the left button
// works, the right button is the second hand, [E] or [Esc] steps back. The client only sends what was pressed;
// the server judges with its own view of the player (camera position + control rotation) and its own clock.
#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "RYTactileStation.generated.h"

class ACH_Prisoner;
class APC_PrisonerController;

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
	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) = 0;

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

	/** One line under the crosshair while working, e.g. "[LMB] Sik  [E] Birak" */
	virtual FText TactileHint() const { return FText::GetEmpty(); }
};
