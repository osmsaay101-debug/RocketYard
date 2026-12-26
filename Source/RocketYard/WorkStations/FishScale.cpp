#include "WorkStations/FishScale.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/OddityLocal.h"
#include "WorkStations/SeaCatch.h"

namespace FishScale
{
	// Where the parts sit on SM_FishScale (build_fish_station_g163.py)
	const FVector PanAt(0.0, 10.0, 74.0);
	const FVector WindowAt(0.0, -24.21, 95.69); // the middle of the glass, 1.6 mm before it
	const FRotator WindowLean(0.f, 0.f, -18.f); // it looks along +Y and a little up
	constexpr int32 Places = 4;                 // figures
	constexpr int32 Commas = Places * 7;        // the first instance of the two commas: behind the second figure, behind the third
	constexpr double FirstX = -11.4;            // the middle of the first figure
	constexpr double Pitch = 5.9;               // from one figure to the next
	constexpr double Bar = 3.95;                // from one corner of a figure to the next; a bar is 3.7 cm long
	constexpr double Slant = 0.10;              // the figures lean a little to the right
	const FVector UnitAt(10.1, 0.0, -4.0);
	/** Which bars are on: top, right above, right below, bottom, left below, left above, middle */
	const uint8 On[] = { 0b0111111, 0b0000110, 0b1011011, 0b1001111, 0b1100110, 0b1101101, 0b1111101, 0b0000111, 0b1111111, 0b1101111 };
	constexpr float LookEvery = 0.2f;
	constexpr float SettledAfter = 0.6f; // the figures have to stand before the weight counts
	constexpr double PanFloor = 0.5;     // cm above the pan's origin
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
	Window = CreateDefaultSubobject<USceneComponent>(TEXT("ScaleWindow"));
	Window->SetupAttachment(Body);
	Window->SetRelativeLocationAndRotation(FishScale::WindowAt, FishScale::WindowLean);
	Bars = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("ScaleBars"));
	Bars->SetupAttachment(Window);
	Bars->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Game/Art/Fishing/Station/SM_FishScale_Segment.SM_FishScale_Segment")).Object);
	Bars->SetNumCustomDataFloats(1);
	Unit = Part(TEXT("ScaleUnit"), TEXT("SM_FishScale_Kg"), Window);
	Unit->SetRelativeLocation(FishScale::UnitAt);
	Dark = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ScaleDark"));
	Dark->SetupAttachment(Window);
	Dark->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Engine/BasicShapes/Plane.Plane")).Object);
	Dark->SetRelativeTransform(FTransform(FQuat::FindBetweenNormals(FVector::UpVector, FVector::RightVector), FVector(0.0, -0.05, 0.0), FVector(0.313, 0.118, 1.0)));
	for (UStaticMeshComponent* Lit : { static_cast<UStaticMeshComponent*>(Bars), Unit.Get(), Dark.Get() })
	{
		Lit->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Lit->SetCastShadow(false);
	}
	PanRest = FishScale::PanAt;
}

void AFishScale::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	BuildBars();
}

void AFishScale::BeginPlay()
{
	Super::BeginPlay();
	BuildBars();
}

void AFishScale::BuildBars()
{
	using namespace FishScale;
	Bars->ClearInstances();
	if (UMaterialInstanceDynamic* Black = Bars->GetMaterial(0) ? UMaterialInstanceDynamic::Create(Bars->GetMaterial(0), Dark) : nullptr)
	{
		Black->SetFlags(RF_Transient); // not into the map
		Black->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.006f, 0.004f, 0.003f));
		Black->SetScalarParameterValue(TEXT("Glow"), 1.f);
		Dark->SetMaterial(0, Black);
	}
	auto Add = [this](double X, double Z, bool bUpright, double Long)
	{
		const FQuat Turn = bUpright ? FRotator(90.0 - FMath::RadiansToDegrees(FMath::Atan(Slant)), 0.0, 0.0).Quaternion() : FQuat::Identity;
		Bars->AddInstance(FTransform(Turn, FVector(X + Slant * Z, 0.0, Z), FVector(Long, 1.0, 1.0)));
	};
	const double H = Bar * 0.5;
	for (int32 i = 0; i < Places; ++i)
	{
		const double X = FirstX + Pitch * i;
		Add(X, Bar, false, 1.0);
		Add(X + H, H, true, 1.0);
		Add(X + H, -H, true, 1.0);
		Add(X, -Bar, false, 1.0);
		Add(X - H, -H, true, 1.0);
		Add(X - H, H, true, 1.0);
		Add(X, 0.0, false, 1.0);
	}
	for (int32 i = 1; i <= 2; ++i)
	{
		Add(FirstX + Pitch * (i + 0.5), -Bar - 0.2, true, 0.38);
	}
	Shown.Reset();
	ShowFigures(FiguresFor(Kg));
}

FString AFishScale::FiguresFor(float InKg)
{
	return FRYSeaCatch::KgText(FMath::Clamp(InKg, 0.f, 999.9f)).Replace(TEXT(" kg"), TEXT(""));
}

void AFishScale::ShowFigures(const FString& Text)
{
	using namespace FishScale;
	if (Text == Shown || Bars->GetInstanceCount() < Commas + 2)
	{
		return;
	}
	Shown = Text;
	int32 Comma = INDEX_NONE;
	Text.FindChar(TEXT(','), Comma);
	const FString Digits = Text.Replace(TEXT(","), TEXT(""));
	const int32 Blank = Places - Digits.Len(); // it stands to the right
	for (int32 i = 0; i < Places; ++i)
	{
		const int32 Digit = i >= Blank ? Digits[i - Blank] - TEXT('0') : -1;
		const uint8 Mask = Digit >= 0 && Digit <= 9 ? On[Digit] : 0;
		for (int32 b = 0; b < 7; ++b)
		{
			Bars->SetCustomDataValue(i * 7 + b, 0, (Mask >> b) & 1 ? 1.f : 0.f, false);
		}
	}
	for (int32 i = 0; i < 2; ++i)
	{
		Bars->SetCustomDataValue(Commas + i, 0, Comma != INDEX_NONE && Comma - 1 + Blank == i + 1 ? 1.f : 0.f, i == 1);
	}
}

void AFishScale::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AFishScale, Kg);
}

void AFishScale::ServerWeigh()
{
	ACaveOddity* Piece = GetPiece();
	const float Sum = Piece ? Piece->GetKg() : 0.f;
	LyingFor = Piece && FMath::IsNearlyEqual(Sum, Kg, 0.01f) ? LyingFor + FishScale::LookEvery : 0.f;
	if (LyingFor >= FishScale::SettledAfter)
	{
		Piece->NoteWeighed();
		if (const ACH_Prisoner* By = LaidBy.Get())
		{
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(By->GetController()))
			{
				bool bHeavy = false;
				const FString Line = FRYSeaCatch::WeightLine(Piece->GetGoods(), bHeavy);
				const int32 Counts = Piece->IsWholeFish() ? Piece->GetGoods().QuotaValue : 1; // G-198
				PC->Client_ShowStatusMessage(FText::FromString((Line.IsEmpty() ? TEXT("Tartı: ") + FRYSeaCatch::KgText(Sum) : Line + (bHeavy ? TEXT("   Ortalamadan ağır!") : TEXT("")))
					+ (Counts > 1 ? FString::Printf(TEXT("   Kotada %d balık sayılır."), Counts) : FString())),
					bHeavy ? ENotifySeverity::Success : ENotifySeverity::Info);
			}
			LaidBy = nullptr;
		}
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
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Pan->GetComponentLocation(), 0.45f, 1.7f);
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
	// It counts up to the weight, trembles once and stands
	const float Now = Swing.Update(Kg, FMath::Min(DeltaSeconds, 0.05f), 2.4f, 0.62f);
	bStill = FMath::Abs(Now - Kg) < 0.004f + 0.002f * Kg && FMath::Abs(Swing.Velocity) < 0.02f + 0.01f * Kg;
	ShowFigures(FiguresFor(bStill ? Kg : FMath::Max(0.f, Now)));
	Pan->SetRelativeLocation(PanRest - FVector(0.0, 0.0, 1.5 * (1.0 - FMath::Exp(-0.25 * FMath::Max(0.f, Now))))); // its stem reaches 7 cm into the housing
}

FText AFishScale::GetInteractPrompt_Implementation() const
{
	const ACaveOddity* Piece = GetPiece();
	const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const ACH_Prisoner* Me = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (const ACaveOddity* OnBack = Piece || !OddLocal::HandsFree(Me) ? nullptr : ACaveOddity::OnBackOf(Me)) // G-198
	{
		return RYUseKeys::Line(ERYUse::Use, TEXT("TARTIYA KOY: ") + ACaveOddity::Upper(OnBack->GetFindName()));
	}
	// (with something in his hands the line is that of the thing he holds: "TARTIYA KOY")
	return Piece ? IInteractableInterface::Execute_GetInteractPrompt(Piece) : INVTEXT("TARTI BOŞ: balığı eline al, buraya koy");
}

ERYUse AFishScale::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	const ACaveOddity* Piece = GetPiece();
	return Piece ? IInteractableInterface::Execute_GetUseKind(Piece, Who, Hit) : ERYUse::Use;
}

void AFishScale::Interact_Implementation(AController* Interactor)
{
	// The piece itself asks who he is, how far away he stands and how often he does it
	if (ACaveOddity* Piece = HasAuthority() ? GetPiece() : nullptr)
	{
		IInteractableInterface::Execute_Interact(Piece, Interactor);
		return;
	}
	// G-198: the fish on his back. Who: on his feet with free hands. How far: the server's own trace found the scale, and he stands near it. How often: afterwards none hangs there
	ACH_Prisoner* Who = HasAuthority() && Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (ACaveOddity* OnBack = ACaveOddity::OnBackOf(Who); OnBack && OddLocal::HandsFree(Who) && FVector::Dist(Who->GetActorLocation(), GetActorLocation()) < 330.0)
	{
		LayOn(OnBack, Who);
	}
}

ACaveOddity* AFishScale::GetPiece() const
{
	TArray<ACaveOddity*> On;
	ACaveOddity::GoodsOn(this, On);
	return On.Num() > 0 ? On[0] : nullptr;
}

bool AFishScale::LayOn(ACaveOddity* Piece, ACH_Prisoner* By)
{
	const ACaveOddity* There = GetPiece();
	if (!HasAuthority() || !IsValid(Piece) || (There && There != Piece))
	{
		return false;
	}
	// Along the tray, its middle over the middle of the pan; what is wider than the tray keeps off the display behind it
	const FVector Half = Piece->GetHalfSize();
	const bool bTurn = Half.Y > Half.X; // a fish or a log is longer across
	Piece->StowAt(Pan, FTransform(FRotator(0.0, bTurn ? 90.0 : 0.0, 0.0), FVector(0.0, FMath::Max(0.0, FMath::Min(Half.X, Half.Y) - 20.0), FishScale::PanFloor + Half.Z)));
	LaidBy = By;
	LyingFor = 0.f;
	LookTimer = 0.f;
	return true;
}

void AFishScale::PutBeside(ACaveOddity* Piece) const
{
	Piece->SetActorLocation(GetActorTransform().TransformPosition(FVector(0.0, 50.0 + Piece->GetHalfSize().Size2D(), 60.0)), false, nullptr, ETeleportType::TeleportPhysics);
	Piece->Spill(FVector::ZeroVector);
}
