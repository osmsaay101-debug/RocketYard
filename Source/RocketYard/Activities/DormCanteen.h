#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "Engine/DataTable.h"
#include "GameFramework/Actor.h"
#include "DormCanteen.generated.h"

class ACanteenItem;
class ACH_Prisoner;
class UAnimSequence;
class UBoxComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class ECanteenKind : uint8
{
	Cigarette,
	Drink,
	/** A toilet paper roll for an empty holder (ADormFixture) */
	Paper
};

/** G-115: one row of DT_Canteen */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYCanteenRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen", meta = (ClampMin = "1"))
	int32 Price = 10;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen")
	ECanteenKind Kind = ECanteenKind::Drink;

	/** Sips or puffs */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen", meta = (ClampMin = "1", ClampMax = "20"))
	int32 Uses = 1;

	/** Energy that all of it together gives back; 100 is a full bar */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen", meta = (ClampMin = "0"))
	float Energy = 0.f;

	/** The last sip makes him fast for so long (UCOMP_Stamina::StartBoost), s */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen", meta = (ClampMin = "0"))
	float BoostSeconds = 0.f;

	/** What stands on the shelf, origin at the middle of its bottom, front to +X */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen")
	TObjectPtr<UStaticMesh> Mesh;

	/** What he holds in his hand; null: the same */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen")
	TObjectPtr<UStaticMesh> HandMesh;

	/** Where the fist closes round it, above its bottom (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen")
	float GripHeight = 6.f;

	/** Its place on the shelf, in the canteen's space (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen")
	FVector Place = FVector::ZeroVector;
};

/** Something from the canteen in somebody's hand */
USTRUCT()
struct FCanteenTreat
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<ACH_Prisoner> Who;

	/** Row of DT_Canteen, counted from the top */
	UPROPERTY()
	uint8 Product = 0;

	UPROPERTY()
	uint8 UsesLeft = 0;
};

/** A short thing everybody sees and hears */
UENUM()
enum class ECanteenFx : uint8
{
	Buy,
	Use,
	PutDown
};

/**
 * G-115: the canteen of the dorm, where the kitchen was. No shop window: the products stand on the shelf, the one under the crosshair
 * comes forward a little and [E] buys it with the player's own money. It is then in his hand: a click is a sip or a puff, the drop key
 * puts it on the ground (ACanteenItem), and a paper roll goes into an empty holder beside a toilet (ADormFixture).
 * The aim is the client's (a guest's view reaches the server late); who, how far, how often and the money are the server's.
 */
UCLASS()
class ROCKETYARD_API ADormCanteen : public AActor, public IInteractableInterface
{
	GENERATED_BODY()
	friend class FRYCanteenTest;
	friend class ACanteenItem;

public:
	ADormCanteen();

	/** Where the game mode puts it: its middle on the ground, the counter to +X */
	static const FVector Spot;
	static constexpr float SpotYaw = 0.f;

	/** The canteen of this world, null when there is none */
	static ADormCanteen* Get(const UObject* WorldContext);

	/** What he has in his hand from here, null when nothing */
	static const FCanteenTreat* TreatOf(const ACH_Prisoner* Prisoner);
	static bool HoldsPaper(const ACH_Prisoner* Prisoner);
	/** Server: the roll leaves his hand for good; false = he has none */
	static bool TakePaper(ACH_Prisoner* Prisoner);

	/** Owning client, [E]: buys what he points at. False: he points at nothing here */
	static bool HandleUseKey(ACH_Prisoner* Prisoner);
	/** Owning client, left click: a sip or a puff */
	static bool HandleClick(ACH_Prisoner* Prisoner);
	/** Owning client: the line for what he holds */
	static FText HandsPrompt(const ACH_Prisoner* Prisoner);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::None; }

	// ---- server; each of them checks who, how far and how often by itself
	void ServerBuy(ACH_Prisoner* Prisoner, int32 Product);
	void ServerUse(ACH_Prisoner* Prisoner);
	/** The drop key: it lies on the ground before him; false = he has nothing, or there is no room */
	bool ServerDrop(ACH_Prisoner* Prisoner);
	/** Takes something somebody put down, with as much in it as there was */
	void ServerTake(ACH_Prisoner* Prisoner, ACanteenItem* Item);

	// ---- settings
	/** Farthest his body may be from the product (cm), measured by the server */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen")
	float BuyRange = 320.f;

	/** The server sells to a prisoner at most this often (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen", meta = (ClampMin = "0.05"))
	float BuyCooldown = 0.5f;

	/** One sip or puff takes this long (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen", meta = (ClampMin = "0.2"))
	float UseSeconds = 1.6f;

	/** So near a product's middle the line of sight has to pass (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen")
	float PointRadius = 22.f;

	/** How far the product he points at comes out and up (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen")
	FVector Lift = FVector(5.0, 0.0, 2.5);

	static constexpr int32 MaxProducts = 12;

protected:
	UPROPERTY(Replicated)
	TArray<FCanteenTreat> InHand;

	/** Looks and sounds only. Unreliable: what matters is replicated above */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Fx(ACH_Prisoner* Who, ECanteenFx Fx, uint8 Product);

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> Hut;

	/** The rest of the goods behind those for sale */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> Stock;

	/** Fills the window: what is pointed at through it, and nobody climbs in */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> Window;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<UStaticMeshComponent>> Products;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> Table;

	/** The hand goes to the mouth */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Looks")
	TObjectPtr<UAnimSequence> MouthClip;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Sounds")
	TObjectPtr<USoundBase> CoinSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Sounds")
	TObjectPtr<USoundBase> OpenSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Sounds")
	TObjectPtr<USoundBase> GulpSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Sounds")
	TObjectPtr<USoundBase> PutDownSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Sounds")
	TObjectPtr<USoundAttenuation> CloseSounds;

private:
	/** Every machine: the table's products onto the shelf */
	void FillShelf();
	const FRYCanteenRow* RowOf(int32 Product) const;
	/** The middle of a product on the shelf (world) */
	FVector MiddleOf(const FRYCanteenRow& Row) const;
	/** What his line of sight goes through the window to, INDEX_NONE when nothing */
	int32 ProductAt(const ACH_Prisoner* Prisoner) const;
	/** On his feet, on a dorm bed or toilet or on a seat of the club, nothing else in his hands */
	static bool CanHold(const ACH_Prisoner* Prisoner);
	/** Something in his hand already, from here or from the club's bar: tells him */
	static bool HasFullHand(const ACH_Prisoner* Prisoner);
	/** The server's clock for this prisoner; true once per Seconds */
	bool TakeTurn(ACH_Prisoner* Prisoner, float Seconds);
	void Give(ACH_Prisoner* Prisoner, uint8 Product, uint8 Uses);
	int32 TreatIndex(const ACH_Prisoner* Prisoner) const;
	void ServerWatch();

	void UpdateShelf(float DeltaSeconds);
	void UpdateHeld(float DeltaSeconds);
	void BlowSmoke(const ACH_Prisoner& Who) const;
	void PlayAt(USoundBase* Sound, const FVector& At, float Volume = 1.f) const;

	/** Rows of the table in its order */
	TArray<FName> Ids;

	// ---- server
	TMap<TWeakObjectPtr<ACH_Prisoner>, double> NextTurn;
	float WatchClock = 0.f;

	// ---- looks (this machine)
	int32 LookedAt = INDEX_NONE;
	TArray<float> Lifted;

	struct FHeld
	{
		TWeakObjectPtr<ACH_Prisoner> Who;
		TWeakObjectPtr<UStaticMeshComponent> Thing;
		uint8 Product = 0;
		/** Seconds since the sip or puff began */
		float UseAge = 100.f;
		/** It hangs on the own view, not on the body */
		bool bInView = false;
	};
	TArray<FHeld> Held;
	FHeld* HeldBy(const ACH_Prisoner* Who);
};

/** G-115: something from the canteen that somebody let go of; whoever takes it has as much of it as was left */
UCLASS()
class ROCKETYARD_API ACanteenItem : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ACanteenItem();

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Grab; }
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Take; }

	UPROPERTY(Replicated)
	TObjectPtr<ADormCanteen> Canteen;

	/** As in FCanteenTreat */
	UPROPERTY(Replicated)
	uint8 Product = 0;

	UPROPERTY(Replicated)
	uint8 UsesLeft = 0;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USceneComponent> Bottom;
	/** Only to be looked at: nobody stumbles over a can */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> Box;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> Thing;
};
