#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "Engine/DataTable.h"
#include "GameFramework/Actor.h"
#include "DormCanteen.generated.h"

class ACanteenItem;
class ACH_Prisoner;
class UAnimSequence;
class UAudioComponent;
class UBoxComponent;
class USkeletalMeshComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class ECanteenKind : uint8
{
	/** A pack: goes into the pocket (UCOMP_Smoking) */
	Cigarette,
	Drink,
	/** A toilet paper roll for an empty holder (ADormFixture) */
	Paper,
	/** G-174, G-182: tea or an oralet, at the front of the counter. Nothing is sold there: it fills the glass that he brings from a game table (ATableTea) */
	Tea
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

	/** Sips, or cigarettes in the pack */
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

	/** What he holds in his hand, or lies on the ground: one pack, one can; null: the same */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen")
	TObjectPtr<UStaticMesh> HandMesh;

	/** Where the fist closes round it, above its bottom (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen")
	float GripHeight = 6.f;

	/** Its place on the shelf, in the canteen's space (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen")
	FVector Place = FVector::ZeroVector;

	// ---- G-126, cigarettes only
	/** One burns so long when nobody draws on it (s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen", meta = (ClampMin = "5"))
	float BurnSeconds = 80.f;

	/** The biggest cloud comes of a draw as long as this; a little longer and he coughs (s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen", meta = (ClampMin = "0.5"))
	float HarshSeconds = 2.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen")
	FLinearColor SmokeColor = FLinearColor(0.8f, 0.8f, 0.82f);

	/** G-182, what fills a tea glass: its colour in there. Black: the tea of the model's own picture */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Canteen")
	FLinearColor DrinkColor = FLinearColor::Black;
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
	PutDown,
	/** He has not got the money: the keeper shrugs */
	NoMoney,
	/** G-174: his glass is full again */
	Fill
};

/**
 * G-115: the canteen of the dorm, where the kitchen was. No shop window: the products stand on the shelf, the one under the crosshair
 * comes forward a little, a free right hand points at it (G-210), and [E] or a click buys it with the player's own money. A drink is then in his hand: a click is a sip, the drop key
 * puts it on the ground (ACanteenItem), and a paper roll goes into an empty holder beside a toilet (ADormFixture). A pack of
 * cigarettes goes into his pocket (UCOMP_Smoking).
 * G-125: a man stands behind the counter by day. In the evening he lets the shutter down and nothing is sold until the morning. When
 * that is follows from the island's phase alone, so every machine shows it by itself; what is sold the server decides.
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

	// ---- G-174: the tea glasses of the game tables
	/** He has one in his hand, full or empty */
	static bool HoldsGlass(const ACH_Prisoner* Prisoner);
	/** Sips in a full one */
	static int32 SipsOfTea(const UObject* WorldContext);
	/** Server; ATableTea checks who, how far and how often. Into his hand (false: it cannot be), and out of it for good (its sips, INDEX_NONE: he has none) */
	bool ServerGiveGlass(ACH_Prisoner* Prisoner, uint8 Sips, int32 Drink = INDEX_NONE);
	int32 ServerTakeGlass(ACH_Prisoner* Prisoner, uint8* OutDrink = nullptr);
	/** G-182: what is in a glass is the number of its row. The first of them (tea), and the row (null: that is no drink for a glass); also before there is a canteen */
	static int32 FirstDrink(const UObject* WorldContext);
	static const FRYCanteenRow* DrinkRow(const UObject* WorldContext, int32 Drink);
	/** Server: so many are in somebody's hand or lie on the ground */
	int32 NumGlasses() const;

	/** Owning client, [E]: buys what he points at. False: he points at nothing here */
	static bool HandleUseKey(ACH_Prisoner* Prisoner);
	/** Owning client, left click: a sip; with free hands (G-210) it buys what his finger points at */
	static bool HandleClick(ACH_Prisoner* Prisoner);
	/** Owning client: the line for what he holds */
	static FText HandsPrompt(const ACH_Prisoner* Prisoner);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::None; }

	// ---- server; each of them checks who, how far and how often by itself
	void ServerBuy(ACH_Prisoner* Prisoner, int32 Product);
	void ServerUse(ACH_Prisoner* Prisoner);
	/** The drop key: it lies on the ground before him; false = he has nothing, or there is no room */
	bool ServerDrop(ACH_Prisoner* Prisoner);
	/** Puts it before him on the ground; false = there is no room */
	bool ServerLayDown(ACH_Prisoner* Prisoner, uint8 Product, int32 Uses);
	/** Takes something somebody put down, with as much in it as there was */
	void ServerTake(ACH_Prisoner* Prisoner, ACanteenItem* Item);

	/** Pictures in the editor (never in a game): the shutter and the keeper at that moment, Seconds into Clip (null: he stands there) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	FString Debug_Picture(float Up, float Chained, UAnimSequence* Clip, float Seconds, int32 Serves = -1);

	/** It is day: the counter is open (every machine) */
	bool IsOpenNow() const;

	// ---- the products, by their number in the table
	const FRYCanteenRow* RowOf(int32 Product) const;
	FName NameOf(int32 Product) const { return Ids.IsValidIndex(Product) ? Ids[Product] : NAME_None; }
	int32 NumberOf(FName Name) const { return Ids.IndexOfByKey(Name); }

	/** On his feet, on a dorm bed or toilet or on a seat of the club, nothing else in his hands */
	static bool CanHold(const ACH_Prisoner* Prisoner);
	/** G-210: his right hand is free to point at the shelf: no tool, no drink, no cigarette, nothing carried */
	static bool CanPoint(const ACH_Prisoner* Prisoner);

	// ---- settings
	/** Farthest his body may be from the product (cm), measured by the server */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen")
	float BuyRange = 320.f;

	/** The server sells to a prisoner at most this often (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen", meta = (ClampMin = "0.05"))
	float BuyCooldown = 0.5f;

	/** One sip takes this long (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen", meta = (ClampMin = "0.2"))
	float UseSeconds = 1.6f;

	/** So near a product's middle the line of sight has to pass (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen")
	float PointRadius = 22.f;

	/** How far the product he points at comes out and up (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen")
	FVector Lift = FVector(5.0, 0.0, 2.5);

	/** G-182: the same for the jars at the front of the counter, for whoever has no glass in his hand. With one he gets the nearest */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen")
	float JarRadius = 8.f;

	/** G-125: the shutter runs so fast (cm/s), and he walks so fast behind the counter */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Keeper", meta = (ClampMin = "5"))
	float ShutterSpeed = 26.f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Keeper", meta = (ClampMin = "20"))
	float KeeperSpeed = 85.f;

	/** What he hands over is in the customer's hand so long after the money (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Keeper", meta = (ClampMin = "0"))
	float ServeSeconds = 0.9f;

	static constexpr int32 MaxProducts = 16;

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

	/** G-125: rolls up into its box over the counter */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> Shutter;

	/** The chain he pulls it with */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> Chain;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USkeletalMeshComponent> Keeper;

	/** In his hand while he hands it over */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> Served;

	/** The cloth he wipes the counter with */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Canteen")
	TObjectPtr<UStaticMeshComponent> KeeperRag;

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

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Looks")
	TObjectPtr<UAnimSequence> KeeperIdle;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Looks")
	TObjectPtr<UAnimSequence> KeeperWipe;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Looks")
	TObjectPtr<UAnimSequence> KeeperServe;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Looks")
	TObjectPtr<UAnimSequence> KeeperGreet;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Looks")
	TObjectPtr<UAnimSequence> KeeperShrug;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Looks")
	TObjectPtr<UAnimSequence> KeeperChain;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Looks")
	TObjectPtr<UAnimSequence> KeeperWalk;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Sounds")
	TObjectPtr<USoundBase> ShutterLoop;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Sounds")
	TObjectPtr<USoundBase> ShutterStopSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Sounds")
	TObjectPtr<USoundBase> ShutterLockSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Sounds")
	TArray<TObjectPtr<USoundBase>> KeeperYesSounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Sounds")
	TObjectPtr<USoundBase> KeeperNoSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Sounds")
	TObjectPtr<USoundAttenuation> ShutterFar;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Sounds")
	TObjectPtr<USoundBase> CoinSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Canteen|Sounds")
	TObjectPtr<USoundBase> PourSound;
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
	/** The middle of a product on the shelf (world) */
	FVector MiddleOf(const FRYCanteenRow& Row) const;
	/** What his line of sight goes through the window to, INDEX_NONE when nothing */
	int32 ProductAt(const ACH_Prisoner* Prisoner) const;
	/** Something in his hand already, from here or from the club's bar: tells him */
	static bool HasFullHand(const ACH_Prisoner* Prisoner);
	/** The server's clock for this prisoner; true once per Seconds */
	bool TakeTurn(ACH_Prisoner* Prisoner, float Seconds);
	void Give(ACH_Prisoner* Prisoner, uint8 Product, uint8 Uses);
	/** G-174: a drink for a tea glass */
	bool IsTea(int32 Product) const;
	/** The glass in his hand is not full, or something else is in it */
	bool CanFill(const FCanteenTreat& Glass, int32 Product) const;
	/** Fills the glass in his hand; ServerBuy has looked at the rest */
	void ServerFill(ACH_Prisoner* Prisoner, int32 Product);
	/** What the keeper has in his hand */
	void ShowServed(const FRYCanteenRow* Row);
	int32 TreatIndex(const ACH_Prisoner* Prisoner) const;
	void ServerWatch();

	void UpdateShelf(float DeltaSeconds);
	void UpdateHeld(float DeltaSeconds);
	void PlayAt(USoundBase* Sound, const FVector& At, float Volume = 1.f) const;

	// ---- G-125, every machine for itself
	/** Where the shutter and he are at this hour; the first time at once, then they go there */
	void UpdateHours(float DeltaSeconds);
	void PutShutter();
	void UpdateKeeper(float DeltaSeconds, bool bPulls, bool bWalks, float WantedYaw);
	/** One movement at the counter, then he stands again */
	void KeeperDoes(UAnimSequence* Clip);
	/** Somebody stands before the counter: the nearest one */
	const ACH_Prisoner* FindCustomer() const;

	/** Rows of the table in its order */
	TArray<FName> Ids;

	// ---- server
	TMap<TWeakObjectPtr<ACH_Prisoner>, double> NextTurn;
	float WatchClock = 0.f;

	// ---- looks (this machine)
	int32 LookedAt = INDEX_NONE;

	bool bHoursKnown = false;
	/** 0 = down, 1 = up */
	float ShutterUp = 1.f;
	/** 0 = he stands at the counter, 1 = at the chain */
	float AtChain = 0.f;
	float KeeperYaw = 0.f;
	float ClipTime = 0.f;
	/** What he is doing just now, null: he stands there */
	TWeakObjectPtr<UAnimSequence> Doing;
	float DoingAge = 0.f;
	float WipeWait = 8.f;
	float LookWait = 0.f;
	double LastGreet = -1000.0;
	bool bHadCustomer = false;
	TWeakObjectPtr<const ACH_Prisoner> Customer;
	TWeakObjectPtr<const ACH_Prisoner> ServedTo;
	float ServeAge = 100.f;
	float ClosedAge = 100.f;
	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> ShutterNoise;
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
		/** G-174, a glass of tea: how full it looks (-1: not known yet) */
		float Level = -1.f;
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
