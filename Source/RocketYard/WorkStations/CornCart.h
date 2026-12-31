// Rocket Yard - G-362: the corn cart. A rusty hand cart with a motor: pushed through the field its two rubber rollers strip the cobs off the stalks
// (which bend and stand up again), a wire cage holds them, and a stovepipe throws them where the one behind it looks: into a basket, onto the bed
// of the tuktuk, or at somebody's head. The fuller the cage, the farther they fly, and the sooner it bursts.
// Whoever pushes it walks by himself; the cart hangs before his hands. The server decides where it is, what it takes and where the cobs land;
// his own machine moves it with him at once.
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "GameFramework/Actor.h"
#include "Tactile/RYTactileFX.h"
#include "Tactile/RYTactileStation.h"
#include "WorkStations/CornCartRules.h"
#include "CornCart.generated.h"

class AAI_GuardPatrol;
class ACaveOddity;
class ADenseCornfieldManager;
class APC_PrisonerController;
class UAudioComponent;
class UInstancedStaticMeshComponent;
class USkeletalMeshComponent;

UENUM(BlueprintType)
enum class ERYCornCartMode : uint8
{
	/** It stands, or it is pushed */
	Good,
	/** A stone is in its mouth: it does not move until somebody has kicked it out */
	Jammed,
	/** It has swallowed a mole */
	Mole,
	/** It has burst and does nothing for a moment */
	Burst
};

/** What comes out of the pipe or the mouth */
enum class ERYCartShot : uint8 { Cob, Gold, Mole, Stone };

UCLASS()
class ROCKETYARD_API ACornCart : public AActor, public IInteractableInterface, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ACornCart();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp

	// ---- the hands on it ----
	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual float TactileRange() const override { return 330.f; }
	virtual bool TactileLocksMovement() const override { return false; }
	virtual bool TactilePutsToolAway() const override { return true; }
	virtual bool TactileLocalKey(ACH_Prisoner* Prisoner, const FKey& Key) override;
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	/** Server: the one cart of this field, where the table says; null when that is somewhere else (test maps) */
	static ACornCart* Make(ADenseCornfieldManager* Field);
	static ACornCart* Find(const UWorld* World);
	/** The most he can walk while he pushes it (cm/s); a huge number for everybody else. The server and his machine ask the same */
	static float SpeedCap(const ACH_Prisoner* Prisoner);

	/** The middle of the mouth, on the ground */
	FVector GetMouth() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Farming") ACH_Prisoner* GetPusher() const { return Pusher; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Farming") int32 GetCobs() const { return Cobs; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Farming") ERYCornCartMode GetMode() const { return Mode; }

	/** For tests: so many squares of the field are stripped today */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test") int32 Debug_CountStripped() const;
	/** For tests, server */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_Fill(int32 Count, int32 Gold) { Cage.Cobs = Count; Cage.Gold = Gold; Cobs = static_cast<uint8>(Count); }
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_Swallow(bool bMole);
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_NewDay() { DayShown = -1; }
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_NoSurprises() { bNoSurprises = true; }
	/** For tests: so many are in that basket */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test") int32 Debug_Inside(const AActor* Basket) const;
	/** For tests: stripped squares as this machine shows them, and hats that fly or lie about here */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test") int32 Debug_CountShown() const;
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test") int32 Debug_CountHats() const { return Hats.Num(); }

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<USceneComponent> Foot;
	/** Everything but the wheels shakes with the motor */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<USceneComponent> Shaker;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UStaticMeshComponent> CartBody;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UStaticMeshComponent> RollerLeft;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UStaticMeshComponent> RollerRight;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UStaticMeshComponent> WheelLeft;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UStaticMeshComponent> WheelRight;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UStaticMeshComponent> CartPipe;
	/** The cobs in the cage, and the husks along the stripped rows */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UInstancedStaticMeshComponent> Heap;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UInstancedStaticMeshComponent> Husks;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UAudioComponent> MotorSound;

	UPROPERTY() TObjectPtr<UStaticMesh> CobMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> StoneMesh;
	/** The mole that flies: there is only one at a time */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UStaticMeshComponent> MoleLook;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UStaticMeshComponent> MoleLookHead;
	/** Things in the air, one component each, used again and again */
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Pool;

	UPROPERTY(ReplicatedUsing = OnRep_Pusher) TObjectPtr<ACH_Prisoner> Pusher;
	UPROPERTY(ReplicatedUsing = OnRep_Where) FVector_NetQuantize10 Where = FVector::ZeroVector;
	/** Degrees * 90 */
	UPROPERTY(Replicated) int16 Heading = 0;
	/** The way of the pipe from the cart's own, degrees */
	UPROPERTY(Replicated) int16 PipeWay = 0;
	UPROPERTY(ReplicatedUsing = OnRep_Mode) ERYCornCartMode Mode = ERYCornCartMode::Good;
	UPROPERTY(Replicated) uint8 Cobs = 0;
	UPROPERTY(Replicated) uint8 Strain = 0;
	/** One bit for every square of the field */
	UPROPERTY(ReplicatedUsing = OnRep_Stripped) TArray<uint8> Stripped;

	UFUNCTION() void OnRep_Pusher();
	UFUNCTION() void OnRep_Where();
	UFUNCTION() void OnRep_Mode(ERYCornCartMode Before);
	UFUNCTION() void OnRep_Stripped();

	UFUNCTION(NetMulticast, Unreliable) void Multicast_Shot(FVector_NetQuantize10 From, FVector_NetQuantize10 Speed, uint8 Kind);
	UFUNCTION(NetMulticast, Reliable) void Multicast_Burst(FVector_NetQuantize10 From, int32 Seed, uint8 Count);
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Kick();
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Bonk(FVector_NetQuantize10 At);
	UFUNCTION(NetMulticast, Reliable) void Multicast_HatOff(AAI_GuardPatrol* Guard, FVector_NetQuantize10 Speed);

private:
	struct FShot
	{
		FVector At = FVector::ZeroVector;
		FVector Speed = FVector::ZeroVector;
		ERYCartShot Kind = ERYCartShot::Cob;
		float Age = 0.f;
		FRotator Turn = FRotator::ZeroRotator;
		FRotator Spin = FRotator::ZeroRotator;
		/** Its component in Pool */
		int32 Look = INDEX_NONE;
	};

	struct FHat
	{
		TWeakObjectPtr<USkeletalMeshComponent> Worn;
		TWeakObjectPtr<USkeletalMeshComponent> Loose;
		FVector Middle = FVector::ZeroVector;
		FVector At = FVector::ZeroVector;
		FVector Speed = FVector::ZeroVector;
		FRotator Turn = FRotator::ZeroRotator;
		float Age = 0.f;
		bool bLies = false;
	};

	// ---- where it is: the server, and the machine of who pushes it
	/** It hangs before his hands. False: it is stuck and he has walked on */
	bool Follow(ACH_Prisoner& Who, float DeltaSeconds);
	bool Fits(const FVector& At, float Yaw) const;
	bool GroundAt(const FVector& At, double& OutZ) const;
	FTransform StandingAt(const FVector& At, float Yaw) const;
	void Stand(const FVector& At, float Yaw);

	// ---- server
	void ServerTick(float DeltaSeconds);
	bool MayStand(const FVector& At) const;
	void Strip();
	void Swallow(bool bMole);
	void Fire(ERYCartShot Kind, float Speed);
	void Blow();
	void LetGo(ERYTactileEndReason Reason);
	void ShoveAside();
	void NewDay(int32 Day);
	void SetMode(ERYCornCartMode To);
	/** What the shot meets between two points; true: it is over */
	bool Lands(const FShot& Shot, const FVector& From, const FVector& To);
	void Lie(const FShot& Shot, const FVector& At, const FVector& Toss);

	// ---- every machine
	void AddShot(const FVector& From, const FVector& Speed, ERYCartShot Kind);
	void StepShots(float DeltaSeconds);
	void StepHats(float DeltaSeconds);
	/** Whether the shot is over for the eye: ground, basket, bed */
	bool SeemsOver(const FVector& From, const FVector& To, const FVector& Speed) const;
	void ShowCart(float DeltaSeconds);
	void ShowSound(float DeltaSeconds);
	void ShowHands();
	void ShowStripped();
	FTransform PipeFoot() const;
	/** Where he looks: the way of the pipe from the cart's own (degrees), kept within PipeSide */
	float PipeFor(const ACH_Prisoner& Who) const;

	// ---- the squares
	ADenseCornfieldManager* Field() const;
	int32 Columns() const;
	int32 Rows() const;
	int32 SquareAt(const FVector& At) const;
	bool IsStripped(int32 Index) const { return Stripped.IsValidIndex(Index / 8) && (Stripped[Index / 8] >> (Index % 8) & 1) != 0; }

	mutable TWeakObjectPtr<ADenseCornfieldManager> FieldKept;
	FRYCornCage Cage;
	TArray<FShot> Shots;
	TArray<FHat> Hats;
	int32 ToThrow = 0;
	int32 KicksLeft = 0;
	double NextShot = 0.0, NextKick = 0.0, NextGrab = 0.0, NextShove = 0.0, Until = 0.0;
	int32 DayShown = -1;
	/** Cobs of the moles that still come out behind the one it has swallowed */
	int32 StolenInside = 0;
	TWeakObjectPtr<ACH_Prisoner> LastPusher;
	/** Every machine: whose body looks where the cart goes, and only his eyes (and the pipe) where the mouse points */
	TWeakObjectPtr<ACH_Prisoner> BodyHeld;
	void HoldBody(ACH_Prisoner* Who);
	bool bNoSurprises = false;
	TMap<TWeakObjectPtr<const AActor>, double> HitAt;

	// ---- what is seen here
	/** On the server and on the machine of who pushes it this is where it is */
	FVector SeenAt = FVector::ZeroVector;
	float SeenYaw = 0.f;
	FVector LastAt = FVector::ZeroVector;
	float Pace = 0.f;
	float Rolled = 0.f, Turned = 0.f, Rev = 0.f, SeenPipe = 0.f, Jolt = 0.f, Kickback = 0.f;
	int32 ShownCobs = -1;
	double NextSmoke = 0.0, NextSqueal = 0.0, NextRustle = 0.0, NextSpark = 0.0;
	double LocalSince = 0.0;
	TArray<uint8> ShownStripped;
	/** The corn of the field by squares, and how each stood before the cart came */
	TMap<int32, TArray<int32>> CornIn;
	TMap<int32, FTransform> CornWas;
	bool bPlaced = false;
};
