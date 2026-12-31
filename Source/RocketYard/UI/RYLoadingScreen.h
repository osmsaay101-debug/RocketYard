// Rocket Yard - G-364: the loading screen. A map loads on the game thread, so nothing was drawn meanwhile and the game seemed to hang after a
// click. Now the engine's movie player draws this from a thread of its own: the wall of a cell, and the marks a prisoner counts days with.
// Four upright scratches grow as the time goes by (how long a map takes is known from the last time), the one across them comes only when the
// map is really there. The first moments of the new map, still jerky, are hidden by the same screen in the viewport; then it fades.

#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include "Engine/World.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "RYLoadingScreen.generated.h"

class SRYLoadingWall;
class UTexture2D;
struct FWorldContext;

/** How far the marks are. Asked by the thread that draws, whichever that is just now */
class ROCKETYARD_API FRYLoadingClock
{
public:
	static constexpr int32 UprightMarks = 4;
	static constexpr int32 AllMarks = UprightMarks + 1;

	FRYLoadingClock(double Now, float InExpected);

	/** The map is there: the rest of the marks quickly, then the one across */
	void SetLoaded();
	/** Marks drawn at this moment, 0 to AllMarks; never goes back */
	float Advance(double Now);
	/** 1, and down to 0 once everything is drawn */
	float GetOpacity() const;
	bool IsOver() const { return GetOpacity() <= 0.f; }

	/** Share of the upright marks after this share of the time expected: even at first, slower and slower if it takes longer, never all of it */
	static float ShareAt(float TimeShare);

private:
	mutable FCriticalSection Lock;
	double Start;
	double Last;
	float Expected;
	float Shown = 0.f;
	float Rest = 0.f;
	bool bLoaded = false;
};

UCLASS()
class ROCKETYARD_API URYLoadingScreen : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

private:
	void OnPreLoadMap(const FString& MapName);
	void OnPreLoadMapInEditor(const FWorldContext& Context, const FString& MapName);
	void OnSeamlessTravel(UWorld* World, const FString& MapName);
	void OnWorldMade(UWorld* World, const FWorldInitializationValues Values);
	void OnPostLoadMap(UWorld* World);

	void Begin(const FString& MapName);
	void SetUpMovie() const;
	TSharedRef<SRYLoadingWall> MakeWall() const;
	/** The same screen over the game itself, while its frames come again */
	void Cover();
	void Uncover();
	bool Tick(float DeltaSeconds);
	/** The new map runs smoothly and the player is in it */
	bool HasSettled(float DeltaSeconds);

	UPROPERTY(Transient) TObjectPtr<UTexture2D> WallPicture;
	UPROPERTY(Transient) TObjectPtr<UTexture2D> MarksPicture;

	TSharedPtr<FRYLoadingClock> Clock;
	TSharedPtr<SRYLoadingWall> Wall;
	FTSTicker::FDelegateHandle Ticker;
	FString Loading;
	double StartedAt = 0.0;
	double ArrivedAt = 0.0;
	int32 CalmFrames = 0;
	bool bLoaded = false;
	/** On the way of "play again": from island to island without leaving the game */
	bool bSeamless = false;
};
