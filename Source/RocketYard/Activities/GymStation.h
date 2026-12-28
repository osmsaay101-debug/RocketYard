#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "GymStation.generated.h"

class ACH_Prisoner;
class UBoxComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMeshComponent;
struct FRYSeatGrips;

UENUM(BlueprintType)
enum class EGymStationType : uint8
{
	PullUp,
	Dips,
	/** Bench press; the station draws the barbell */
	Bench
};

/** What everybody needs to see the same exercise; the times are the server's clock */
USTRUCT()
struct FRYGymReps
{
	GENERATED_BODY()

	/** He got on */
	UPROPERTY()
	double GotOn = 0.0;

	/** The last repetition began; 0 = none yet */
	UPROPERTY()
	double Since = 0.0;

	/** How far it goes, 255 = all the way. He is too tired for more than a part of it */
	UPROPERTY()
	uint8 Reach = 0;

	/** Whole ones since he got on */
	UPROPERTY()
	uint16 Count = 0;
};

/**
 * G-124: the bars and the bench of the dorm yard. The steel stays on the map; this is what one can do on it.
 *
 * [F] gets on and off, [Space] gets off, the left mouse button is one repetition. The prisoner "sits" on SeatPoint like on every other seat; his
 * body clip and his eyes follow Phase(), which every machine works out from the server's start time. Nothing is won here, it only costs energy.
 */
UCLASS()
class ROCKETYARD_API AGymStation : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AGymStation();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void PostInitializeComponents() override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Server: puts everything one can use into the gym that stands on the map (this, the bag and the weights) */
	static void SpawnForYard(UWorld* World);
	/** The same for a picture in the editor */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Gym", meta = (WorldContext = "Context"))
	static void SpawnForYardPicture(const UObject* Context);
	/** For pictures and tests: one station of this kind over the piece of steel at Where */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Gym", meta = (WorldContext = "Context"))
	static AGymStation* SpawnOver(const UObject* Context, EGymStationType What, const FTransform& Where, FVector BarMiddle);

	/** The station this prisoner is on, on every machine */
	static AGymStation* SatOn(const ACH_Prisoner* Prisoner);

	/** Owning client: the left mouse button. True = he is on a station */
	static bool HandleClick(ACH_Prisoner* Prisoner);
	static FText HandsPrompt(const ACH_Prisoner* Prisoner);

	/** Server: one repetition */
	void ServerRep(ACH_Prisoner* Prisoner);
	/** Server */
	void StandUp(ACH_Prisoner* Prisoner);

	/** 0 = arms straight .. 1 = the other end of the movement; the same for the body, the eyes and the hands within one frame */
	float Phase() const;
	/** His eyes, from the seat point. G-148: only the movement carries them; a head that turns stays where it is, so where he looks does not matter */
	FVector GetSeatEye() const;
	/** How far he can turn his head up there. Further round he would look at where his own arms begin */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Gym")
	FRotator LimitView(const FRotator& View) const;
	float GetSeatViewPitch() const;
	/** G-102's grips: both hands on the bar, and where his shoulders are */
	bool FillGrips(const ACH_Prisoner* Prisoner, FRYSeatGrips& Out) const;

	/** Pictures: stays at this part of the repetition; below 0 = off */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Gym")
	void Debug_HoldAt(float Part);
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Gym")
	void Debug_PutOn(ACH_Prisoner* Prisoner, bool bOtherSide);

	EGymStationType GetType() const { return Type; }

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::None; }
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Ride; }

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Gym")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Gym")
	TObjectPtr<UBoxComponent> InteractBox;

	/** He may face either way along or across the bars; the bench has one */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Gym")
	TArray<TObjectPtr<USceneComponent>> SeatPoints;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Gym")
	TObjectPtr<UStaticMeshComponent> Barbell;

	UPROPERTY(ReplicatedUsing = OnRep_Setup)
	EGymStationType Type = EGymStationType::PullUp;

	/** The middle between his hands on the steel, in the actor's space (the barbell: in its hooks) */
	UPROPERTY(ReplicatedUsing = OnRep_Setup)
	FVector_NetQuantize10 BarMiddle = FVector::ZeroVector;

	UPROPERTY(ReplicatedUsing = OnRep_Occupant)
	TObjectPtr<ACH_Prisoner> Occupant;

	UPROPERTY(ReplicatedUsing = OnRep_Reps)
	FRYGymReps Reps;

	UFUNCTION()
	void OnRep_Setup();
	UFUNCTION()
	void OnRep_Occupant();
	UFUNCTION()
	void OnRep_Reps(const FRYGymReps& Old);

	/** One repetition there and back (s): pull-up, dip, bench press */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	FVector RepSeconds = FVector(1.7, 1.45, 1.9);

	/** What it costs; more than comes back meanwhile */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	FVector RepEnergy = FVector(26.0, 21.0, 27.0);

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float UseRange = 330.f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	float UseCooldown = 0.45f;

	/** He gets a good hold first; on the bench the barbell comes out of its hooks meanwhile (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Gym")
	FVector ReadyAfter = FVector(0.35, 0.35, 1.25);

	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> CreakSounds;
	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> ClankSounds;
	UPROPERTY()
	TObjectPtr<USoundBase> RackSound;
	UPROPERTY()
	TObjectPtr<USoundAttenuation> NearSound;

private:
	void Setup();
	void GetOn(ACH_Prisoner* Prisoner);
	void StartRep();
	double ServerNow() const;
	bool IsOccupied() const;
	int32 Kind() const { return static_cast<int32>(Type); }
	/** Works out Phase and the barbell's place once per frame, whoever asks first */
	void Refresh() const;
	/** The barbell in the bench's seat space */
	FVector BarAt(float Part) const;
	void Tell(const ACH_Prisoner* Prisoner, const TCHAR* Text) const;
	void PlayHere(USoundBase* Sound, float Volume, float PitchFrom = 0.94f, float PitchTo = 1.06f) const;

	double NextUseTime = 0.0;
	/** Server: he has clicked again before the last one was over */
	bool bAgain = false;
	/** G-148, guests: the news of this repetition came so much later (s); it begins at its beginning all the same and ends with the others' */
	double Late = 0.0;

	mutable uint64 FreshFrame = MAX_uint64;
	mutable float Part = 0.f;
	/** Where the barbell is drawn (the bench's seat space) */
	mutable FVector BarNow = FVector::ZeroVector;
	FVector BarLeft = FVector::ZeroVector;
	/** Seconds since it was let go; below 0 = it lies in its hooks */
	float BarBack = -1.f;
	bool bWasOn = false;
	float HeldAt = -1.f;
};
