// Rocket Yard - G-09: the wheel of fortune on the casino ship: [E] pays and turns it, it pays the number under the flap.
#pragma once

#include "CoreMinimal.h"
#include "Activities/CasinoGame.h"
#include "PrizeWheel.generated.h"

USTRUCT()
struct FWheelSpin
{
	GENERATED_BODY()

	UPROPERTY() uint8 Count = 0;
	/** 0..15, and where in it the flap comes to rest (-100..100) */
	UPROPERTY() uint8 Segment = 0;
	UPROPERTY() int8 Rest = 0;
	UPROPERTY() int32 Prize = 0;
	UPROPERTY() double At = -100.0;
	UPROPERTY() TObjectPtr<ACH_Prisoner> Who;
};

UCLASS()
class ROCKETYARD_API APrizeWheel : public ACasinoGame
{
	GENERATED_BODY()

public:
	APrizeWheel();

	static constexpr int32 NumSegments = 16;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Pull; }

	/** Tests: "count segment prize turning" */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString GetTestState() const;

protected:
	virtual void ServerUse(APC_PrisonerController* Player, ACH_Prisoner* Prisoner) override;
	virtual bool TickGame(float DeltaSeconds) override;
	virtual void ServerCutShort() override;

	UPROPERTY(ReplicatedUsing = OnRep_Spin)
	FWheelSpin Spin;
	UFUNCTION() void OnRep_Spin();

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Rotor;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Flap;
	UPROPERTY() TObjectPtr<USoundBase> TickSound;
	UPROPERTY() TObjectPtr<USoundBase> WinSound;
	UPROPERTY() TObjectPtr<USoundBase> JackpotSound;

private:
	bool IsTurning() const;
	/** Where the wheel comes to rest, degrees of roll */
	float RestRoll() const;
	void SetRoll(float Roll);

	/** Server: a turn is paid for and not settled yet, by whom and for how much */
	bool bOwes = false;
	FCasinoPayee Payee;
	int32 Paid = 0;
	uint8 SeenCount = 0;
	bool bCheered = true;
	float FromRoll = 0.f;
	float RollNow = 0.f;
	float FlapNow = 0.f;
};
