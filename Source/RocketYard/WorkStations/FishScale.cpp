#include "WorkStations/FishScale.h"

#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/SeaCatch.h"

namespace FishScale
{
	// Where the parts sit on SM_FishScale (build_fish_station_g163.py)
	const FVector PanAt(0.0, 10.0, 74.0);
	const FVector NeedleAt(0.0, -22.95, 92.84);
	const FRotator DialLean(0.f, 0.f, -18.f); // its face looks along +Y and a little up
	constexpr float NeedleStart = -150.f;     // 0 kg; straight up is the middle of the dial, clockwise for who reads it
	const FVector FiguresAt(0.0, -20.1, 81.2);
	const FRotator FiguresTurn(18.f, 90.f, 0.f);
	constexpr float LookEvery = 0.2f;
	constexpr float SettledAfter = 0.6f; // the needle has to stand before the weight counts
	constexpr float PanGives = 0.03f;    // cm per kg
}

AFishScale::AFishScale()
{
	bReplicates = true;
	SetNetUpdateFrequency(5.f);
	PrimaryActorTick.bCanEverTick = true;
	auto Part = [this](const TCHAR* Name, const TCHAR* Asset, USceneComponent* Parent)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		if (Parent)
		{
			C->SetupAttachment(Parent);
		}
		C->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Fishing/Station/%s.%s"), Asset, Asset)).Object);
		return C;
	};
	Body = Part(TEXT("ScaleBody"), TEXT("SM_FishScale"), nullptr);
	SetRootComponent(Body);
	Body->SetCollisionProfileName(TEXT("BlockAll"));
	Pan = Part(TEXT("ScalePan"), TEXT("SM_FishScale_Pan"), Body);
	Pan->SetRelativeLocation(FishScale::PanAt);
	Pan->SetCollisionProfileName(TEXT("BlockAll"));
	Needle = Part(TEXT("ScaleNeedle"), TEXT("SM_FishScale_Needle"), Body);
	Needle->SetRelativeLocationAndRotation(FishScale::NeedleAt, (FishScale::DialLean.Quaternion() * FRotator(-FishScale::NeedleStart, 0.f, 0.f).Quaternion()).Rotator());
	Needle->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Figures = CreateDefaultSubobject<UTextRenderComponent>(TEXT("ScaleFigures"));
	Figures->SetupAttachment(Body);
	Figures->SetRelativeLocationAndRotation(FishScale::FiguresAt, FishScale::FiguresTurn);
	Figures->SetHorizontalAlignment(EHTA_Center);
	Figures->SetVerticalAlignment(EVRTA_TextCenter);
	Figures->SetWorldSize(2.4f);
	Figures->SetTextRenderColor(FColor(28, 24, 20));
	Figures->SetText(FText::FromString(FRYSeaCatch::KgText(0.f)));
	PanRest = FishScale::PanAt;
}

void AFishScale::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AFishScale, Kg);
}

void AFishScale::ServerWeigh()
{
	TArray<ACaveOddity*> Near, On;
	const FVector Middle = Pan->GetComponentLocation();
	ACaveOddity::GoodsNear(GetWorld(), Middle, PanHalfLength + PanHeight, Near);
	float Sum = 0.f;
	for (ACaveOddity* Piece : Near)
	{
		// Its middle over the pan: a long fish may hang over the rim on both sides
		const FVector At = GetActorTransform().InverseTransformPosition(Piece->GetActorLocation()) - GetActorTransform().InverseTransformPosition(Middle);
		if (FMath::Abs(At.X) <= PanHalfLength && FMath::Abs(At.Y) <= PanHalfWidth && At.Z > -4.0 && At.Z < PanHeight)
		{
			Sum += Piece->GetKg();
			On.Add(Piece);
		}
	}
	LyingFor = On.Num() > 0 && FMath::IsNearlyEqual(Sum, Kg, 0.01f) ? LyingFor + FishScale::LookEvery : 0.f;
	if (LyingFor >= FishScale::SettledAfter && On.Num() == 1)
	{
		On[0]->NoteWeighed();
	}
	if (!FMath::IsNearlyEqual(Sum, Kg, 0.004f))
	{
		Kg = Sum;
		OnRep_Kg();
		ForceNetUpdate();
	}
}

void AFishScale::OnRep_Kg()
{
	bStill = false;
	Figures->SetText(FText::FromString(FRYSeaCatch::KgText(Kg)));
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Pan->GetComponentLocation(), 0.45f, 0.7f);
}

void AFishScale::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority() && (LookTimer += DeltaSeconds) >= FishScale::LookEvery)
	{
		LookTimer = 0.f;
		ServerWeigh();
	}
	if (bStill || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const float Want = FMath::Min(Kg / FullKg, 1.03f) * FullDegrees;
	const float Now = Swing.Update(Want, FMath::Min(DeltaSeconds, 0.05f), 1.6f, 0.28f);
	Needle->SetRelativeRotation(FishScale::DialLean.Quaternion() * FRotator(-(FishScale::NeedleStart + Now), 0.f, 0.f).Quaternion());
	Pan->SetRelativeLocation(PanRest - FVector(0.0, 0.0, FMath::Min(Kg, FullKg) * FishScale::PanGives));
	bStill = FMath::Abs(Now - Want) < 0.1f && FMath::Abs(Swing.Velocity) < 0.5f;
}

FText AFishScale::GetInteractPrompt_Implementation() const
{
	return FText::FromString(Kg > 0.f ? TEXT("TARTI: ") + FRYSeaCatch::KgText(Kg) : FString(TEXT("TARTI: balığı üstüne koy")));
}
