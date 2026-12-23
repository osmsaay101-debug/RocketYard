#pragma once

#include "CoreMinimal.h"
#include "Player/COMP_PowerTool.h"
#include "COMP_FishingNet.generated.h"

class AFishingNet;

/**
 * G-87: the throw net, tool slot 8. Held down it is swung back, let go it flies (the server times the button itself). While it is
 * out (AFishingNet) only its rope is in the hand, and holding the button pulls it in.
 */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_FishingNet : public UCOMP_PowerTool
{
	GENERATED_BODY()

public:
	UCOMP_FishingNet();

	static constexpr int32 ToolSlot = 8;
	/** Where the rope leaves the fist on SM_Tool_NetRope */
	static inline const FVector RopeEnd = FVector(6.0, 0.0, 5.0);

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual int32 GetSlot() const override { return ToolSlot; }
	virtual bool IsOwned() const override;
	virtual UStaticMesh* GetBodyMesh() const override;
	virtual void SetHeld(bool bHeld) override;
	virtual FTransform GetViewPose(const FVector& Loc, const FRotator& Rot, float Scale) const override;
	/** How it rests in the own view */
	static FRotator RestingPose() { return FRotator(4.f, -24.f, -4.f); }

	/** The net that is out; null = it is in his hand */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing") AFishingNet* GetNet() const { return Net; }
	/** 0..1, how far it is swung back on this machine */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing") float GetCharge() const { return Charge; }
	/** Seconds until it is folded again (this machine) */
	float GetRestLeft() const;
	/** The hand end of the rope (world) */
	FVector GetRopeHand() const;

	/** Server: the net is back (or gone) */
	void ServerNetBack(AFishingNet* Which);

protected:
	UPROPERTY(EditDefaultsOnly, Category = "Net|Look") TObjectPtr<UStaticMesh> RopeInHand;
	UPROPERTY(EditDefaultsOnly, Category = "Net|Sound") TArray<TObjectPtr<USoundBase>> ThrowSounds;

	virtual void ServerSwitched(bool bRun, double Now) override;
	virtual void OnTakenOut(bool bInHand) override;
	virtual void MakeParts() override {}
	virtual void UpdateFeel(float DeltaSeconds) override;
	virtual void AddViewMotion(FVector& Move, FRotator& Turn) const override {}
	virtual void Debug_Own() override;
	virtual FString Debug_Say() const override;

private:
	UFUNCTION() void OnRep_Net();
	void ServerThrow(float Power);
	/** The hand's mesh and the time to fold it, on every machine when the net leaves or comes back */
	void NetChanged();

	UPROPERTY(ReplicatedUsing = OnRep_Net) TObjectPtr<AFishingNet> Net;

	/** Server: since when it is swung back; below 0 = not */
	double ChargeStart = -1.0;
	double FoldedAt = 0.0;
	float Charge = 0.f;
	/** The hands' stroke while pulling */
	float Stroke = 0.f;
	float PullShare = 0.f;
};
