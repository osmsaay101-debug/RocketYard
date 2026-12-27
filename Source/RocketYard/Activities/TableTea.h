// Rocket Yard - G-174: the tea of a game table (okey, pişti, batak). Every stool has its glass: whoever sits there drinks it sip by sip with
// [X], and it gets lower for everybody to see. An empty one is taken with [E], filled at the tea stove of the canteen (ADormCanteen) and put
// back onto a saucer. It gives nothing: it is tea. Also here: where the ashtrays of a table stand.
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "TableTea.generated.h"

class ACH_Prisoner;
class ASeatedGameTable;
class UAnimSequence;
class UBoxComponent;
class UMaterialInterface;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Stands on its table, made by the server. How much is in each glass only the server decides (Levels, replicated); the glasses one sees are
 * the table's own (ASeatedGameTable::Teas), told by M_Yard_TeaLevel how full they are and whether only the saucer is there.
 */
UCLASS(NotPlaceable)
class ROCKETYARD_API ATableTea : public AActor, public IInteractableInterface
{
	GENERATED_BODY()
	friend class FRYSmokePackTest;

public:
	ATableTea();

	/** One per stool */
	static constexpr int32 NumGlasses = 4;
	/** Only the saucer is there: somebody has the glass */
	static constexpr uint8 Away = 255;

	/** Server, when a table begins: four full glasses */
	static void LayOn(ASeatedGameTable* On);
	/** What stands on this table (null: nothing, or it is not here yet) */
	static ATableTea* Of(const ASeatedGameTable* On);
	/** Sips in the glass before a seated one (INDEX_NONE: he sits at no such table, or it is away) */
	static int32 SipsBefore(const ACH_Prisoner* Prisoner);
	/** Own machine: there is some, and he is not at it already */
	static bool CanSip(const ACH_Prisoner* Prisoner);
	/** What is in it: "Çay", "Kivi Oraleti" (G-182) */
	static FString NameBefore(const ACH_Prisoner* Prisoner);
	/** The ashtray in his reach: of the table he sits at, or one beside him when he stands (false: none) */
	static bool FindAshtray(const ACH_Prisoner* Prisoner, FTransform& OutTray);
	/** The looks of a glass that is not on its table: how full it is (0..1) and of what (FRYCanteenRow::DrinkColor), without its saucer */
	static void DressGlass(UStaticMeshComponent* Glass, float Level, const FLinearColor& Color);

	// ---- server; each of them checks who, how far and how often by itself
	/** From the glass of his own stool */
	void ServerSip(ACH_Prisoner* Prisoner);
	/** He has sat down at a game table with a glass in his hand: it stands on a saucer now (false: no such table, or none is empty) */
	static bool ServerPutOn(const ACH_Prisoner* Prisoner, uint8 Sips, uint8 Drink);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// IInteractableInterface: a glass that can be taken or put back, otherwise the table under it
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;

	/** Tests: "5 4 0 -1", by stool, -1 = away */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	FString GetLevelsText() const;

	// ---- settings
	/** One sip takes this long (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Tea", meta = (ClampMin = "0.5"))
	float SipSeconds = 1.7f;

	/** Farthest his body may be from a glass he takes or puts down (cm), measured by the server */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Tea")
	float Reach = 230.f;

	/** Farthest a standing one may be from an ashtray, over the ground (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Tea")
	float TrayReach = 150.f;

protected:
	UPROPERTY(ReplicatedUsing = OnRep_Table)
	TObjectPtr<ASeatedGameTable> Table;

	/** Sips left in the glass of every stool */
	UPROPERTY(ReplicatedUsing = OnRep_Levels)
	uint8 Levels[4]; // NumGlasses: the header tool wants the number

	/** G-182: what is in it, a row of DT_Canteen (ADormCanteen::DrinkRow) */
	UPROPERTY(ReplicatedUsing = OnRep_Levels)
	uint8 Drinks[4];

	UFUNCTION() void OnRep_Table();
	UFUNCTION() void OnRep_Levels();

	/** Looks and sounds only. Unreliable: what matters is replicated above */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Sip(ACH_Prisoner* Who, uint8 Glass);

	/** Only to be pointed at */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<UBoxComponent>> Boxes;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Tea|Looks")
	TObjectPtr<UStaticMesh> GlassMesh;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Tea|Looks")
	TObjectPtr<UMaterialInterface> LevelLook;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Tea|Looks")
	TObjectPtr<UMaterialInterface> ShellLook;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Tea|Looks")
	TObjectPtr<UAnimSequence> DrinkClip;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Tea|Sounds")
	TArray<TObjectPtr<USoundBase>> GulpSounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Tea|Sounds")
	TObjectPtr<USoundBase> PutDownSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Tea|Sounds")
	TObjectPtr<USoundAttenuation> CloseSounds;

private:
	enum class EDo : uint8 { Nothing, Take, Put };
	/** What the use key does for him, and to which glass: the one his line of sight goes to */
	EDo WhatFor(const ACH_Prisoner* Who, int32& OutGlass) const;
	/** World places, the same on every machine: the glass on its saucer, and an ashtray (stool 0 and 2) */
	static FTransform GlassAt(const ASeatedGameTable& On, int32 Seat);
	static FTransform TrayAt(const ASeatedGameTable& On, int32 Seat);
	void SetUp();
	/** Server */
	void Changed();
	void CheckLost();
	/** This machine */
	void WakeUp() { SetActorTickEnabled(true); }
	void ShowOnTable(int32 Glass, float Level, bool bGone);
	void PlaceCup(int32 Glass);
	FLinearColor ColorOf(int32 Glass) const;
	void PlayAt(USoundBase* Sound, const FVector& At, float Volume) const;

	bool bSetUp = false;
	double NextSip[NumGlasses] = { 0.0, 0.0, 0.0, 0.0 };
	double NextTake[NumGlasses] = { 0.0, 0.0, 0.0, 0.0 };
	int32 LostFor = 0;
	FTimerHandle LostTimer;

	// ---- looks (this machine)
	struct FShown
	{
		float Level = 1.f;
		/** Seconds since the sip began */
		float SipAge = 100.f;
		TWeakObjectPtr<ACH_Prisoner> Who;
		bool bGone = false;
		bool bInView = true;
		int32 Step = 0;
	};
	FShown Shown[NumGlasses];
	/** The glass between the saucer and the lips */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Cups;
};
