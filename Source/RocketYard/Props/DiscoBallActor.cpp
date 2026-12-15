#include "Props/DiscoBallActor.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "UObject/ConstructorHelpers.h"

ADiscoBallActor::ADiscoBallActor()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = false; // Pure deterministic visual spin on all clients

	RootPivot = CreateDefaultSubobject<USceneComponent>(TEXT("RootPivot"));
	SetRootComponent(RootPivot);

	BallMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BallMesh"));
	BallMesh->SetupAttachment(RootPivot);
	BallMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BallMesh->SetCastShadow(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> DiscoMeshFinder(
		TEXT("/Game/Art/Ships/Boat_StripClub/SM_Boat_StripClub_DiscoBall.SM_Boat_StripClub_DiscoBall"));
	if (DiscoMeshFinder.Succeeded())
	{
		BallMesh->SetStaticMesh(DiscoMeshFinder.Object);
	}

	auto ConfigureSpot = [this](USpotLightComponent* Spot, const FLinearColor& Color, float YawDeg)
	{
		Spot->SetupAttachment(BallMesh);
		Spot->SetRelativeLocation(FVector::ZeroVector);
		Spot->SetRelativeRotation(FRotator(-52.f, YawDeg, 0.f));
		Spot->SetLightColor(Color);
		Spot->SetIntensity(220.f);
		Spot->SetAttenuationRadius(720.f);
		Spot->SetInnerConeAngle(10.f);
		Spot->SetOuterConeAngle(22.f);
		Spot->SetCastShadows(false);
	};

	SpotPink = CreateDefaultSubobject<USpotLightComponent>(TEXT("SpotPink"));
	ConfigureSpot(SpotPink, FLinearColor(1.0f, 0.18f, 0.65f, 1.0f), 0.f);

	SpotPurple = CreateDefaultSubobject<USpotLightComponent>(TEXT("SpotPurple"));
	ConfigureSpot(SpotPurple, FLinearColor(0.58f, 0.16f, 1.0f, 1.0f), 120.f);

	SpotGold = CreateDefaultSubobject<USpotLightComponent>(TEXT("SpotGold"));
	ConfigureSpot(SpotGold, FLinearColor(1.0f, 0.72f, 0.22f, 1.0f), 240.f);
}

void ADiscoBallActor::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (BallMesh)
	{
		BallMesh->AddLocalRotation(FRotator(0.f, SpinSpeedDegPerSec * DeltaTime, 0.f));
	}
}
