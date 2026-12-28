#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "Player/CH_Prisoner.h"
#include "DormFixture.generated.h"

class UAudioComponent;
class UBoxComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/** G-47: what a dorm fixture is */
UENUM(BlueprintType)
enum class EDormFixture : uint8
{
	/** lie down: the energy comes back fast */
	Bed,
	/** sit down: noises */
	Toilet,
	/** the tap runs and shuts itself off */
	Sink,
	/** the paper roll beside the toilet, in reach of somebody who sits there */
	Paper,
	/** the cell's lamp with its pull cord */
	Lamp,
	/** the loose objects of all cells (one mesh, nothing to use) */
	Decor
};

/** G-47: a sound every machine plays at the fixture */
UENUM()
enum class EDormSound : uint8
{
	BedCreak,
	Plop,
	Fart,
	TapSqueak,
	LampClick
};

/** G-57: a toilet paper roll. Only the server changes it; the turning and the hanging sheet are played from it on every machine */
USTRUCT()
struct FDormPaperRoll
{
	GENERATED_BODY()

	/** How often it can still be torn, 0 = only the cardboard is left */
	UPROPERTY()
	uint8 TearsLeft = 0;

	/** Paper runs off or hangs down */
	UPROPERTY()
	bool bOut = false;

	/** Server time at which the roll began to turn; it stops by itself SpinSeconds later */
	UPROPERTY()
	double OutSince = 0.0;
};

/**
 * G-47: the things in a dorm cell that can be used. The furniture itself stands on the map as plain static meshes; the
 * server finds it when the match starts and puts one of these at each piece (SpawnForCellblock), so the map stays as it
 * is. Lying and sitting go through the prisoner's own replicated seat (ACH_Prisoner::SitInSeat).
 */
UCLASS()
class ROCKETYARD_API ADormFixture : public AActor, public IInteractableInterface
{
	GENERATED_BODY()
	friend class FRYDormPaperTest;
	friend class FRYCanteenTest;

public:
	ADormFixture();

	/** Server: one fixture for every bed, toilet, sink and paper roll in the cellblock, a lamp in every cell */
	static void SpawnForCellblock(UWorld* World);

	/** The bed or toilet this prisoner is on, null when none */
	static ADormFixture* SatOn(const ACH_Prisoner* Prisoner);

	/**
	 * G-56, his own machine only: the paper roll somebody on a toilet looks at, null when none. The server cannot ask this: a
	 * seated body sends no moves, so a guest's view there stays as it was when he sat down.
	 */
	static ADormFixture* PaperLookedAtFromSeat(const ACH_Prisoner* Prisoner);

	/** His own machine only, what the use keys do for somebody on a bed or a toilet: the paper roll he looks at, else his own seat (get up) */
	static ADormFixture* UsableFromSeat(const ACH_Prisoner* Prisoner);

	/** G-56, server: uses the roll that belongs to the toilet he sits on */
	static void UsePaperFromSeat(ACH_Prisoner* Prisoner);

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;

	/** Server: off the bed / toilet and onto a free spot beside it */
	void StandUp(ACH_Prisoner* Prisoner);

	/** Where the seated prisoner's eyes are, from the seat point (cm; X = the way he faces, Z = up from the floor) */
	FVector GetSeatEye() const;

	/** Where the view from outside looks when he sits / lies down (degrees; G-249: the yaw is counted from the way he faces) */
	float GetSeatViewPitch() const;
	float GetSeatViewYaw() const;

	EDormFixture GetType() const { return Type; }

	/** G-57, server: [E] on the roll. Lets it turn; when paper is out, tears that off */
	void UsePaper();

	/** G-57: from full to empty (every machine) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm|Paper", meta = (ClampMin = "1", ClampMax = "255"))
	int32 TearsPerRoll = 8;

	/** The roll turns this long when nobody tears the paper (s); the sound is as long */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm|Paper", meta = (ClampMin = "0.1"))
	float SpinSeconds = 3.f;

	/** How far the sheet hangs below the roll by then (cm); the roll is 72 cm above the floor */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm|Paper", meta = (ClampMin = "5", ClampMax = "68"))
	float SheetLength = 58.f;

	/** The end that always hangs out (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm|Paper", meta = (ClampMin = "1"))
	float SheetStub = 4.f;

	/** A torn piece falls and is gone after this (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm|Paper", meta = (ClampMin = "0.05"))
	float TornSeconds = 0.5f;

	/** The tap stays open this long (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm")
	float TapSeconds = 12.f;

	/** The server uses a fixture at most this often (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm")
	float UseCooldown = 0.45f;

	/** Farthest a prisoner's body may be from the fixture (cm), measured by the server */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm")
	float UseRange = 330.f;

	/** Farthest the paper roll may hang from the toilet it is used from (cm, flat), measured by the server */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm")
	float SeatPaperRange = 200.f;

	/** Between two noises on the toilet, shortest and longest (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm")
	FVector2D ToiletNoiseSeconds = FVector2D(3.5f, 9.f);

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dorm")
	float LampLumens = 500.f;

protected:
	UPROPERTY(ReplicatedUsing = OnRep_Type, VisibleInstanceOnly, Category = "RocketYard|Dorm")
	EDormFixture Type = EDormFixture::Bed;

	/** The tap runs / the lamp is lit */
	UPROPERTY(ReplicatedUsing = OnRep_On, VisibleInstanceOnly, Category = "RocketYard|Dorm")
	bool bOn = false;

	UPROPERTY(ReplicatedUsing = OnRep_Paper, VisibleInstanceOnly, Category = "RocketYard|Dorm")
	FDormPaperRoll Paper;

	/** Who lies / sits here */
	UPROPERTY(Replicated, VisibleInstanceOnly, Category = "RocketYard|Dorm")
	TObjectPtr<ACH_Prisoner> Occupant;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	/** On the floor; a seated body stands here and faces its +X, the clip puts it on the bed / chair */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USceneComponent> SeatPoint;

	/** Running water, the lamp, the paper roll or the loose objects */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> Mesh;

	/** The lamp's pull cord, or the hanging paper */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> CordMesh;

	UFUNCTION()
	void OnRep_Type();

	UFUNCTION()
	void OnRep_On();

	UFUNCTION()
	void OnRep_Paper(const FDormPaperRoll& Old);

	/** G-57, server: a new day brings a full roll */
	UFUNCTION()
	void HandlePhaseChanged(EDayPhase NewPhase);

	/** G-57, server: a full roll in the holder */
	void NewRoll();

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Sound(EDormSound Sound, uint8 Variant);

private:
	/** Every machine: sizes, places and meshes for the type */
	void ApplyType();
	void ApplyOn();
	bool HasSeat() const { return Type == EDormFixture::Bed || Type == EDormFixture::Toilet; }
	void SitDown(ACH_Prisoner* Prisoner);
	void SetOn(bool bNewOn);
	void ScheduleToiletNoise();

	/** G-57, every machine: sounds and movement for a change of the roll */
	void PlayPaper(const FDormPaperRoll& Old);
	/** G-57, every machine: thickness, turn, hanging sheet and torn piece; false = nothing moves any more */
	bool MovePaper(float DeltaSeconds);
	double ServerNow() const;
	void PlayHere(const TArray<TObjectPtr<USoundBase>>& Set);
	void PlayFor(EDormSound Sound);
	static void Tell(const ACH_Prisoner* Prisoner, const TCHAR* Text);

	UPROPERTY(Transient)
	TObjectPtr<UPointLightComponent> Light;

	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> WaterAudio;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> BulbMaterial;

	/** G-57: the piece that was torn off, on its way down */
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> TornMesh;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> RollMaterial;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> SheetMaterial;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> TornMaterial;

	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> RollAudio;

	UPROPERTY()
	TObjectPtr<USoundAttenuation> NearSound;

	UPROPERTY()
	TObjectPtr<USoundBase> WaterLoop;

	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> Creaks;
	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> Plops;
	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> Farts;
	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> Squeaks;
	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> Papers;
	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> Tears;
	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> Clicks;

	UPROPERTY()
	TObjectPtr<UStaticMesh> WaterMesh;
	UPROPERTY()
	TObjectPtr<UStaticMesh> LampMesh;
	UPROPERTY()
	TObjectPtr<UStaticMesh> LampCordMesh;
	UPROPERTY()
	TObjectPtr<UStaticMesh> DecorMesh;
	UPROPERTY()
	TObjectPtr<UStaticMesh> DecorMeshB;
	UPROPERTY()
	TObjectPtr<UStaticMesh> RollMesh;
	UPROPERTY()
	TObjectPtr<UStaticMesh> SheetMesh;

	bool bTypeApplied = false;
	double NextUseTime = 0.0;

	// G-57, what this machine shows: when the roll began to turn on its clock, paper left (0..1), hanging length (cm), turn (radians),
	// seconds since a piece was torn off (below 0 = none)
	double SpinStart = 0.0;
	float ShownFill = -1.f;
	float ShownLength = 0.f;
	float ShownTurn = 0.f;
	float TornAge = -1.f;
	FTimerHandle OffTimer;
	FTimerHandle NoiseTimer;
};
