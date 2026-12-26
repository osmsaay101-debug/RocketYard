#include "Escape/RocketTaskView.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Escape/RocketAssemblyRules.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Player/CH_Prisoner.h"
#include "UObject/ConstructorHelpers.h"

namespace RocketTaskView
{
	/** The worker's eye is half a metre away: the puffs of URYTactileFX are opaque balls of 10-20 cm and would cover all he sees. Rust falls down in crumbs */
	FRYBurstParams Grit(const FLinearColor& Color, int32 Count)
	{
		FRYBurstParams P = FRYBurstParams::Dust(Color, Count * 2);
		P.bSpheres = false; P.Speed = 70.f; P.Gravity = 700.f; P.Drag = 0.8f; P.Life = 0.5f; P.SizeCm = 0.6f; P.EndSizeScale = 0.4f;
		return P;
	}

	/** The same for the steam of a valve */
	FRYBurstParams Whiff(int32 Count)
	{
		FRYBurstParams P = FRYBurstParams::Steam(Count);
		P.Speed = 150.f; P.Life = 0.5f; P.SizeCm = 0.8f; P.EndSizeScale = 2.2f;
		return P;
	}

	// The models of Tools/Blender/build_rocket_tasks_g173.py are made for these places (pictures_a and pictures_b there show the same)
	const TCHAR* const Models[] = {
		TEXT("RivetSheet"), TEXT("Rivet"), TEXT("Hammer"), TEXT("PanelFrame"), TEXT("Arrow"), TEXT("Panel"), TEXT("Bubble"), TEXT("Peg"), TEXT("Glove"), TEXT("SandPlate"),
		TEXT("Hole"), TEXT("RustA"), TEXT("RustB"), TEXT("RustC"), TEXT("SandBlock"), TEXT("Patch"), TEXT("HoistFrame"), TEXT("Load"), TEXT("ChainRun"), TEXT("ChainLinks"),
		TEXT("Manifold"), TEXT("Wheel"), TEXT("StrapBed"), TEXT("Strap"), TEXT("Ratchet"), TEXT("RatchetLever"), TEXT("Mark"), TEXT("Pointer"), TEXT("CableBoard"), TEXT("Cord"),
		TEXT("SwitchBox"), TEXT("Toggle"), TEXT("Lamp"), TEXT("Socket_0"), TEXT("Socket_1"), TEXT("Socket_2"), TEXT("Socket_3"), TEXT("Socket_4"), TEXT("Socket_5"),
		TEXT("Plug_0"), TEXT("Plug_1"), TEXT("Plug_2"), TEXT("Plug_3"), TEXT("Plug_4"), TEXT("Plug_5") };
	/** Of G-120's gauge */
	const TCHAR* const Needle = TEXT("SM_Rig_Needle");
	const TCHAR* const BandMark = TEXT("SM_Rig_GaugeMark");

	constexpr float SeenFrom = 3000.f; // cm
	const FLinearColor Green(0.08f, 0.8f, 0.16f), Amber(1.f, 0.45f, 0.06f), Red(0.9f, 0.05f, 0.02f);

	/** Board space (cm): Right and Up as the player sees it, Front out of the board to him */
	FVector At(double Front, double Right, double Up)
	{
		return FVector(Front, -Right, Up);
	}

	/** Counterclockwise for the player */
	FQuat Roll(double Degrees)
	{
		return FRotator(0.0, 0.0, Degrees).Quaternion();
	}

	const FVector Elbow = At(52.0, 20.0, -44.0); // below the player's right side
	constexpr double DialUp = 7.4, DialSweep = 240.0; // the small gauges over the valves
	constexpr double ChainLink = 4.4;

	/** 1 at 0, 0 from Width on, without a corner */
	float Bump(double Off, double Width)
	{
		return FMath::SmoothStep(0.f, 1.f, static_cast<float>(1.0 - FMath::Abs(Off) / Width));
	}
}

// ---------------------------------------------------------------------------------------------------------- framing

FVector2D FRocketFraming::HalfView(float Fov, float ScreenAspect, bool bKeepsHeight, float CameraAspect)
{
	const double Wide = FMath::Tan(FMath::DegreesToRadians(Fov * 0.5));
	const double Aspect = FMath::Max(0.1f, ScreenAspect);
	const double Up = bKeepsHeight ? Wide / CameraAspect : Wide / Aspect;
	return FVector2D(Up * Aspect, Up);
}

double FRocketFraming::Distance(const FVector2D& HalfBoard, const FVector2D& HalfSeen, double Nearest)
{
	return FMath::Max(Nearest, 1.04 * FMath::Max(HalfBoard.X / HalfSeen.X, HalfBoard.Y / HalfSeen.Y));
}

FVector2D FRocketFraming::OnScreenOf(const UObject* WorldContext, float Fov)
{
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	const UGameInstance* Game = World ? World->GetGameInstance() : nullptr;
	const APlayerController* Player = Game ? Game->GetFirstLocalPlayerController(World) : nullptr;
	const ULocalPlayer* Local = Player ? Player->GetLocalPlayer() : nullptr;
	FVector2D Size = FVector2D::ZeroVector;
	if (Local && Local->ViewportClient)
	{
		Local->ViewportClient->GetViewportSize(Size);
	}
	const float Aspect = Size.X > 1.0 && Size.Y > 1.0 ? static_cast<float>(Size.X / Size.Y) : 16.f / 9.f;
	const EAspectRatioAxisConstraint Keeps = Local ? Local->AspectRatioAxisConstraint.GetValue() : AspectRatio_MaintainYFOV;
	return HalfView(Fov, Aspect, Keeps == AspectRatio_MaintainYFOV || (Keeps == AspectRatio_MajorAxisFOV && Aspect < 1.f));
}

// ---------------------------------------------------------------------------------------------------------- the actor

ARocketTaskView::ARocketTaskView()
{
	bReplicates = false;
	SetCanBeDamaged(false);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);

	auto Load = [this](const FString& Key, const FString& Asset)
	{
		ConstructorHelpers::FObjectFinder<UStaticMesh> Finder(*FString::Printf(TEXT("/Game/Art/Tactile/%s.%s"), *Asset, *Asset));
		Pieces.Add(FName(*Key)).Mesh = Finder.Object;
	};
	for (const TCHAR* Name : RocketTaskView::Models)
	{
		Load(Name, FString::Printf(TEXT("SM_Task_%s"), Name));
	}
	Load(RocketTaskView::Needle, RocketTaskView::Needle);
	Load(RocketTaskView::BandMark, RocketTaskView::BandMark);
}

void ARocketTaskView::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Settles -= DeltaSeconds;
	if (Shown)
	{
		Step = DeltaSeconds;
		Draw(*Shown, false);
	}
	if (!Shown || Settles <= 0.f)
	{
		SetActorTickEnabled(false);
	}
}

void ARocketTaskView::ShowWorker(const RYRocket::FLogic& Work, float DeltaSeconds)
{
	Shown.Reset();
	SetActorTickEnabled(false);
	Step = DeltaSeconds;
	Draw(Work, true);
}

void ARocketTaskView::ShowOthers(const TSharedPtr<RYRocket::FLogic>& Work)
{
	Shown = Work;
	Settles = 1.5f;
	Step = 0.f;
	if (Shown)
	{
		Draw(*Shown, false);
	}
	SetActorTickEnabled(Shown.IsValid());
}

UStaticMeshComponent* ARocketTaskView::Put(const TCHAR* Mesh, const FTransform& Where)
{
	FRocketTaskPieces* Kind = Pieces.Find(FName(Mesh));
	if (!Kind || !Kind->Mesh)
	{
		return nullptr;
	}
	if (!Kind->Shown.IsValidIndex(Kind->Used))
	{
		UStaticMeshComponent* New = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
		New->SetMobility(EComponentMobility::Movable);
		New->SetupAttachment(RootComponent);
		New->SetStaticMesh(Kind->Mesh);
		New->SetCollisionProfileName(TEXT("NoCollision"));
		New->SetGenerateOverlapEvents(false);
		New->SetCanEverAffectNavigation(false);
		New->SetCastShadow(Kind->Mesh->GetBounds().SphereRadius > 9.f);
		New->SetCullDistance(RocketTaskView::SeenFrom);
		New->RegisterComponent();
		Kind->Shown.Add(New);
	}
	UStaticMeshComponent* Piece = Kind->Shown[Kind->Used++];
	Piece->SetRelativeTransform(Where);
	Piece->SetVisibility(true);
	return Piece;
}

void ARocketTaskView::Tint(UStaticMeshComponent* Piece, const FLinearColor& Color, float Glow)
{
	if (!Piece)
	{
		return;
	}
	Tinted.Add(Piece);
	UMaterialInstanceDynamic* Own = Piece->GetNumOverrideMaterials() > 0 ? Cast<UMaterialInstanceDynamic>(Piece->GetMaterial(0)) : nullptr;
	Own = Own ? Own : URYTactileFX::Paint(Piece, FLinearColor::White, 1.f);
	if (Own)
	{
		Own->SetVectorParameterValue(TEXT("Color"), Color);
		Own->SetScalarParameterValue(TEXT("Glow"), Glow);
	}
}

void ARocketTaskView::PutGlove(const FVector& Grip, const FVector& Thumb, const FVector& Elbow, bool bLeft)
{
	// the glove's bar is its Z; its arm leaves 27 degrees beside its X
	const float Side = bLeft ? -1.f : 1.f;
	const FVector Up = Thumb.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FVector Arm = Elbow - Grip;
	const FQuat Turn = FRotationMatrix::MakeFromZX(Up, Arm - Up * (Arm | Up)).ToQuat() * FRotator(0.f, 27.1f * Side, 0.f).Quaternion();
	Put(TEXT("Glove"), FTransform(Turn, Grip, FVector(1.f, Side, 1.f)));
}

float ARocketTaskView::Slide(float& Now, double Goal, float Speed) const
{
	Now = bFresh ? static_cast<float>(Goal) : FMath::FInterpTo(Now, static_cast<float>(Goal), Step, Speed);
	return Now;
}

const FVector& ARocketTaskView::Slide(FVector& Now, const FVector& Goal, float Speed) const
{
	Now = bFresh ? Goal : FMath::VInterpTo(Now, Goal, Step, Speed);
	return Now;
}

void ARocketTaskView::Draw(const RYRocket::FLogic& Work, bool bHands)
{
	for (TPair<FName, FRocketTaskPieces>& Kind : Pieces)
	{
		Kind.Value.Used = 0;
	}
	Tinted.Reset();
	const int32 Task = Work.Board ? Work.MiddleKind() : -1;
	const int32 Lies = Task < 0 ? -1 : Task + 32 * Work.Stage + 256 * Work.Look;
	if (Lies != Board)
	{
		Board = Lies;
		Eyes = FEyes();
		bFresh = true;
	}
	const bool bAtIt = bHands && Work.HasBoard();
	switch (Task)
	{
	case RYRocket::TaskRivets: DrawRivets(Work, bAtIt); break;
	case RYRocket::TaskPanel: DrawPanel(Work, bAtIt); break;
	case RYRocket::TaskSand: DrawSand(Work, bAtIt); break;
	case RYRocket::TaskHoist: DrawHoist(Work, bAtIt); break;
	case RYRocket::TaskValves: DrawValves(Work, bAtIt); break;
	case RYRocket::TaskStraps: DrawStraps(Work, bAtIt); break;
	case RYRocket::TaskCables: DrawCables(Work, bAtIt); break;
	case RYRocket::TaskSpark: DrawSpark(Work, bAtIt); break;
	default: break;
	}
	bFresh = false;
	for (TPair<FName, FRocketTaskPieces>& Kind : Pieces)
	{
		for (int32 i = 0; i < Kind.Value.Shown.Num(); ++i)
		{
			UStaticMeshComponent* Piece = Kind.Value.Shown[i];
			if (i >= Kind.Value.Used)
			{
				Piece->SetVisibility(false);
			}
			else if (Piece->GetNumOverrideMaterials() > 0 && !Tinted.Contains(Piece))
			{
				Piece->EmptyOverrideMaterials(); // the model's own look again
			}
		}
	}
}

// ---------------------------------------------------------------------------------------------------------- the tasks

void ARocketTaskView::DrawRivets(const RYRocket::FLogic& Work, bool bHands)
{
	using namespace RocketTaskView;
	const RYRocket::FRivets& B = static_cast<const RYRocket::FRivets&>(*Work.Board);
	auto Height = [this](int32 I) { return FMath::Lerp(1.0, 0.38, static_cast<double>(Eyes.Share[I])); };
	Put(TEXT("RivetSheet"), FTransform::Identity);
	for (int32 i = 0; i < RYRocket::FRivets::NumRivets; ++i)
	{
		Slide(Eyes.Share[i], B.Done[i], 24.f);
		const double Wide = FMath::Lerp(1.0, 1.45, static_cast<double>(Eyes.Share[i]));
		UStaticMeshComponent* Rivet = Put(TEXT("Rivet"), FTransform(FQuat::Identity, At(0.9, B.X[i], B.Y[i]), FVector(Height(i), Wide, Wide)));
		if (bHands && B.Done[i] < 1)
		{
			// still hot; the one under the hammer is brightest when the next blow has to fall
			const float Now = B.On == i ? Bump(B.Since - B.Period[i], 0.24) : 0.f;
			Tint(Rivet, FMath::Lerp(FLinearColor(0.42f, 0.035f, 0.008f), FLinearColor(1.f, 0.46f, 0.1f), Now), 0.5f + 4.f * Now);
		}
	}
	if (!bHands || B.IsDone())
	{
		return;
	}
	// the hammer swings about the hand at the end of its handle, which points down to the player's right
	const FVector Handle = At(0.30, 0.70, -0.65).GetSafeNormal();
	const FVector Head(5.1, 0.0, 0.0);
	const FVector Pivot = Head + Handle * 24.0;
	const FVector Axis = FVector(0.0, 0.65, -0.70).GetSafeNormal();
	const bool bOn = B.On >= 0;
	const FVector Goal = bOn ? At(0.9 + 3.4 * Height(B.On), B.X[B.On], B.Y[B.On]) : At(5.0, Work.HX, Work.HY);
	Slide(Eyes.Hand, Goal, 34.f);
	Slide(Eyes.Swing, bOn ? B.Lift() : B.Stun > 0 ? 1.4 : 0.5, bOn ? 60.f : 12.f);
	const FQuat Turn(Axis, 0.65 * Eyes.Swing);
	const FTransform Hammer(Turn, Eyes.Hand + Pivot - Turn.RotateVector(Pivot));
	Put(TEXT("Hammer"), Hammer);
	PutGlove(Hammer.TransformPosition(Head + Handle * 17.0), Turn.RotateVector(-Handle), Elbow);
}

void ARocketTaskView::DrawPanel(const RYRocket::FLogic& Work, bool bHands)
{
	using namespace RocketTaskView;
	const RYRocket::FPanel& B = static_cast<const RYRocket::FPanel&>(*Work.Board);
	const int32 First = B.First();
	const bool bIn = First >= RYRocket::FPanel::Pegs;
	Put(TEXT("PanelFrame"), FTransform::Identity);
	const double Left = Slide(Eyes.Glow[0], bIn ? 0.0 : B.Edge[0], 24.f), Right = Slide(Eyes.Glow[1], bIn ? 0.0 : B.Edge[1], 24.f);
	Slide(Eyes.Front, bIn ? 1.7 : 3.7, 8.f);
	const FTransform Pose(Roll(FMath::RadiansToDegrees(FMath::Atan2(Right - Left, RYRocket::FPanel::HalfWidth * 2.0))), At(Eyes.Front, 0.0, (Left + Right) * 0.5));
	auto OnPanel = [&Pose](double Front, double Side, double Up) { return Pose.TransformPosition(At(Front, Side, Up)); };
	Put(TEXT("Panel"), Pose);
	Put(TEXT("Bubble"), FTransform(Pose.GetRotation(), OnPanel(3.05, FMath::Clamp((Right - Left) * 0.4, -2.6, 2.6), 6.7)));
	const double Corners[RYRocket::FPanel::Pegs][2] = { { -21.5, 7.2 }, { 21.5, 7.2 }, { 21.5, -7.2 }, { -21.5, -7.2 } };
	for (int32 i = 0; i < RYRocket::FPanel::Pegs; ++i)
	{
		const double In = B.Done[i] >= 1 ? 1.0 : i == First ? FMath::Clamp(B.Fits / RYRocket::FPanel::HoldFor, 0.0, 1.0) * 0.85 : 0.0;
		Put(TEXT("Peg"), FTransform(Pose.GetRotation(), OnPanel(FMath::Lerp(4.35, 1.15, static_cast<double>(Slide(Eyes.Share[i], In, 16.f))), Corners[i][0], Corners[i][1])));
	}
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const double Way = Side ? 1.0 : -1.0;
		UStaticMeshComponent* Arrow = Put(TEXT("Arrow"), FTransform(Roll(Side ? 0.0 : 180.0), At(4.3, 28.4 * Way, 0.0)));
		if (bHands && (bIn || FMath::Abs(B.Edge[Side]) <= RYRocket::FPanel::Fit * Work.Ease()))
		{
			Tint(Arrow, Green, 1.8f);
		}
		if (bHands && !bIn)
		{
			const double Off = Slide(Eyes.Aside[Side], B.bGrip[Side] ? 0.0 : 1.0, 14.f);
			PutGlove(OnPanel(4.6 + 5.0 * Off, 24.0 * Way + 2.0 * Way * Off, -2.0 * Off), Pose.TransformVector(FVector::UpVector), At(60.0, Side ? 40.0 : -26.0, -24.0), Side == 0);
		}
	}
}

void ARocketTaskView::DrawSand(const RYRocket::FLogic& Work, bool bHands)
{
	using namespace RocketTaskView;
	const RYRocket::FSand& B = static_cast<const RYRocket::FSand&>(*Work.Board);
	constexpr int32 PatchPiece = RYRocket::FSand::Cells;
	Put(TEXT("SandPlate"), FTransform::Identity);
	Put(TEXT("Hole"), FTransform(At(0.0, B.HoleX, B.HoleY)));
	static const TCHAR* const Rust[] = { TEXT("RustA"), TEXT("RustB"), TEXT("RustC") };
	for (int32 i = 0; i < PatchPiece; ++i)
	{
		const double Left = 1.0 - Slide(Eyes.Share[i], B.Done[i], 14.f);
		if (Left > 0.03)
		{
			Put(Rust[i % 3], FTransform(Roll(i * 97.0), At(0.0, B.X[i], B.Y[i]), FVector(0.3 + 0.7 * Left, 0.35 + 0.65 * Left, 0.35 + 0.65 * Left)));
		}
	}
	const bool bPatched = B.Done[PatchPiece] >= 1;
	if (bPatched || (bHands && B.IsClean()))
	{
		const FVector Goal = bPatched ? At(0.0, B.HoleX, B.HoleY) : At(Work.bDown ? 1.5 : 3.6, Work.HX, Work.HY);
		Slide(Eyes.Spot[0], Goal, 22.f);
		Put(TEXT("Patch"), FTransform(Eyes.Spot[0]));
		if (bHands && !bPatched)
		{
			PutGlove(Eyes.Spot[0] + At(0.4, 6.2, -1.5), At(0.0, -0.2, 1.0), Elbow);
		}
		return;
	}
	if (bHands)
	{
		// the paper on its block: down on the plate, up, or torn off
		Slide(Eyes.Front, B.Torn > 0 ? 6.0 : B.bRubs ? 0.1 : Work.bDown ? 0.4 : 2.2, 16.f);
		const FVector Block = At(Eyes.Front, Work.HX, Work.HY);
		Eyes.Spot[0] = Block;
		Put(TEXT("SandBlock"), FTransform(Roll(17.2), Block));
		PutGlove(Block + At(4.9, 0.0, 0.0), At(0.0, -0.955, -0.296), Elbow);
	}
}

void ARocketTaskView::DrawHoist(const RYRocket::FLogic& Work, bool bHands)
{
	using namespace RocketTaskView;
	const RYRocket::FHoist& B = static_cast<const RYRocket::FHoist&>(*Work.Board);
	const double High = Slide(Eyes.Share[0], B.Height(), 14.f);
	const double Run = FMath::Fmod(static_cast<double>(Slide(Eyes.Share[1], B.Chain, 20.f)), ChainLink);
	const double LoadUp = -5.0 + 12.6 * High;
	const double Sway = High < 1.0 && GetWorld() ? 0.9 * FMath::Sin(FMath::Fmod(GetWorld()->GetTimeSeconds(), 1000.0) * 2.1) : 0.0;
	Put(TEXT("HoistFrame"), FTransform::Identity);
	Put(TEXT("Load"), FTransform(Roll(Sway), At(5.2, -10.0, LoadUp)));
	for (double Up = LoadUp + ChainLink; Up < 13.0; Up += ChainLink)
	{
		Put(TEXT("ChainLinks"), FTransform(At(5.2, -10.0, Up)));
	}
	// the endless chain: the strand in front comes down with the hand, the other one goes up
	Put(TEXT("ChainRun"), FTransform(At(3.6, 10.8, -0.7 + ChainLink * 0.5 - Run)));
	Put(TEXT("ChainRun"), FTransform(FRotator(0.f, 90.f, 0.f), At(3.6, 19.2, -0.7 - ChainLink * 0.5 + Run)));
	if (!bHands || B.IsDone())
	{
		return;
	}
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const RYRocket::FHoist::FArm& Arm = B.Arms[Side];
		Slide(Eyes.Glow[Side], Arm.bGrip ? 7.5 - 16.0 * FMath::Min(1.0, Arm.Pull) : 7.5 - (Side ? 0.0 : 3.5), Arm.bGrip ? 40.f : 12.f);
		Slide(Eyes.Aside[Side], Arm.bGrip ? 0.0 : 1.0, Arm.bGrip ? 30.f : 14.f);
		PutGlove(At(3.6 + 4.6 * Eyes.Aside[Side], 10.8 + (Side ? 2.0 : -2.0) * Eyes.Aside[Side], Eyes.Glow[Side]), FVector::UpVector, Side ? At(60.0, 30.0, -26.0) : At(60.0, -14.0, -28.0), Side == 0);
	}
}

void ARocketTaskView::DrawValves(const RYRocket::FLogic& Work, bool bHands)
{
	using namespace RocketTaskView;
	using RYRocket::FValves;
	const FValves& B = static_cast<const FValves&>(*Work.Board);
	const FVector Small(0.6);
	Put(TEXT("Manifold"), FTransform::Identity);
	for (int32 i = 0; i < FValves::NumValves; ++i)
	{
		const double X = FValves::WheelX(i);
		Put(TEXT("Wheel"), FTransform(Roll(-FMath::RadiansToDegrees(Slide(Eyes.Share[i], B.Angle[i], 22.f))), At(5.2, X, FValves::WheelY)));
		if (bFresh)
		{
			Eyes.Needle[i].Snap(static_cast<float>(B.Press[i]));
		}
		Eyes.Needle[i].Update(static_cast<float>(B.Press[i]), Step, 3.5f, 0.55f);
		Put(Needle, FTransform(Roll(-(Eyes.Needle[i].Value - 0.5) * DialSweep), At(3.75, X, DialUp), Small));
		constexpr int32 Marks = 5;
		for (int32 k = 0; k < Marks; ++k)
		{
			const double Value = B.Mid[i] + FValves::Half * Work.Ease() * ((k + 0.5) / Marks * 2.0 - 1.0);
			Tint(Put(BandMark, FTransform(Roll(-(Value - 0.5) * DialSweep), At(3.4, X, DialUp), Small)), Green, B.Done[i] >= 1 ? 2.6f : 1.4f);
		}
	}
	if (!bHands || B.IsDone())
	{
		return;
	}
	FVector Grip = At(8.8, Work.HX, Work.HY), Thumb = FVector::UpVector;
	if (B.Held >= 0)
	{
		const double Turn = FMath::Atan2(Work.HY - FValves::WheelY, Work.HX - FValves::WheelX(B.Held));
		Grip = At(6.4, FValves::WheelX(B.Held) + 5.0 * FMath::Cos(Turn), FValves::WheelY + 5.0 * FMath::Sin(Turn));
		Thumb = At(0.0, -FMath::Sin(Turn), FMath::Cos(Turn)); // along the rim
		Thumb *= (Thumb | At(0.0, -0.5, 0.87)) < 0.0 ? -1.0 : 1.0; // the wrist does not turn over
	}
	Slide(Eyes.Hand, Grip, 30.f);
	Slide(Eyes.Thumb, Thumb, 12.f);
	PutGlove(Eyes.Hand, Eyes.Thumb, Elbow);
}

void ARocketTaskView::DrawStraps(const RYRocket::FLogic& Work, bool bHands)
{
	using namespace RocketTaskView;
	using RYRocket::FStraps;
	const FStraps& B = static_cast<const FStraps&>(*Work.Board);
	auto Height = [](double Pull) { return -9.0 + 18.0 * Pull; };
	Put(TEXT("StrapBed"), FTransform::Identity);
	for (int32 i = 0; i < FStraps::NumStraps; ++i)
	{
		const double X = FStraps::StrapX(i);
		const bool bLocked = B.Done[i] >= 1;
		const double Angle = Slide(Eyes.Share[i], bLocked ? -78.0 : -42.0 + 84.0 * B.Lever[i], 26.f);
		Put(TEXT("Strap"), FTransform(At(0.0, X, 0.0)));
		Put(TEXT("Ratchet"), FTransform(At(3.0, X, -1.0)));
		Put(TEXT("RatchetLever"), FTransform(FRotator(Angle, 0.0, 0.0), At(3.0, X, -1.0)));
		Tint(Put(TEXT("Mark"), FTransform(FQuat::Identity, At(2.95, X + 5.5, Height(B.Mid[i])), FVector(1.0, 1.0, 36.0 * FStraps::Half * Work.Ease()))), Green, bLocked || B.IsGreen(i, Work.Ease()) ? 2.4f : 1.f);
		Put(TEXT("Pointer"), FTransform(At(3.0, X + 5.5, Height(Slide(Eyes.Glow[i], bLocked ? B.Mid[i] : B.Pull[i], 20.f)))));
	}
	if (!bHands || B.IsDone())
	{
		return;
	}
	FVector Grip = At(9.5, Work.HX, Work.HY);
	if (B.Held >= 0)
	{
		const double Turn = FMath::DegreesToRadians(static_cast<double>(Eyes.Share[B.Held]));
		Grip = At(3.0 + 7.9 * FMath::Cos(Turn), FStraps::StrapX(B.Held), -1.0 + 7.9 * FMath::Sin(Turn));
	}
	PutGlove(Slide(Eyes.Hand, Grip, 34.f), At(0.0, -1.0, 0.0), Elbow);
}

void ARocketTaskView::DrawCables(const RYRocket::FLogic& Work, bool bHands)
{
	using namespace RocketTaskView;
	using RYRocket::FCables;
	const FCables& B = static_cast<const FCables&>(*Work.Board);
	static const TCHAR* const Sockets[] = { TEXT("Socket_0"), TEXT("Socket_1"), TEXT("Socket_2"), TEXT("Socket_3"), TEXT("Socket_4"), TEXT("Socket_5") };
	static const TCHAR* const Plugs[] = { TEXT("Plug_0"), TEXT("Plug_1"), TEXT("Plug_2"), TEXT("Plug_3"), TEXT("Plug_4"), TEXT("Plug_5") };
	Put(TEXT("CableBoard"), FTransform::Identity);
	for (int32 i = 0; i < FCables::NumCables; ++i)
	{
		const double Socket = FCables::PlaceX(B.SocketPlace[i]), Root = FCables::PlaceX(B.PlugPlace[i]);
		Put(Sockets[i], FTransform(At(1.4, Socket, FCables::SocketY)));
		const bool bIn = B.Done[i] >= 1, bHeld = B.Held == i;
		const FVector Goal = bIn ? At(2.0, Socket, FCables::SocketY) : bHeld ? At(B.SocketNear(Work.HX, Work.HY, 6.0) >= 0 ? 3.6 : 6.0, Work.HX, Work.HY) : At(1.9, Root, -9.4);
		const FVector End = Slide(Eyes.Spot[i], Goal, bHeld ? 32.f : 13.f);
		Put(Plugs[i], FTransform(End));
		// the cord hangs from below the board to the plug, one curve
		const float Loose = Slide(Eyes.Aside[i], bIn || bHeld ? 1.0 : 0.0, 10.f);
		const FVector P[] = { At(1.7, Root, -11.6), At(FMath::Lerp(3.5, 6.0, static_cast<double>(Loose)), Root, FMath::Lerp(-9.0, -7.5, static_cast<double>(Loose))),
			End + At(FMath::Lerp(1.8, 3.2, static_cast<double>(Loose)), 0.0, FMath::Lerp(-7.0, -9.0, static_cast<double>(Loose))), End + At(1.6, 0.0, -4.2) };
		constexpr int32 Parts = 8;
		FVector From = P[0];
		for (int32 k = 1; k <= Parts; ++k)
		{
			const double T = static_cast<double>(k) / Parts, U = 1.0 - T;
			const FVector To = P[0] * (U * U * U) + P[1] * (3.0 * T * U * U) + P[2] * (3.0 * T * T * U) + P[3] * (T * T * T);
			const double Length = (To - From).Size();
			if (Length > 0.05)
			{
				Put(TEXT("Cord"), FTransform(FQuat::FindBetweenVectors(FVector::UpVector, To - From), From, FVector(1.0, 1.0, Length * 1.06)));
			}
			From = To;
		}
	}
	if (bHands && !B.IsDone())
	{
		const FVector Grip = B.Held >= 0 ? Eyes.Spot[B.Held] + At(1.6, 0.0, -2.6) : At(B.Stun > 0 ? 11.0 : 7.6, Work.HX, Work.HY - 2.6);
		PutGlove(Slide(Eyes.Hand, Grip, 40.f), At(-0.25, 0.0, 1.0), Elbow);
	}
}

void ARocketTaskView::DrawSpark(const RYRocket::FLogic& Work, bool bHands)
{
	using namespace RocketTaskView;
	using RYRocket::FSpark;
	const FSpark& B = static_cast<const FSpark&>(*Work.Board);
	const bool bDone = B.IsDone();
	const int32 Lit = bHands ? B.LampNow() : -1;
	Put(TEXT("SwitchBox"), FTransform::Identity);
	for (int32 i = 0; i < FSpark::Lamps; ++i)
	{
		const double X = FSpark::LampX(i);
		const bool bThrown = bHands && B.Lit > 0 && B.LitLamp == i;
		Put(TEXT("Toggle"), FTransform(FRotator(Slide(Eyes.Share[i], bThrown ? 26.0 : -26.0, 22.f), 0.f, 0.f), At(2.5, X, FSpark::SwitchY)));
		UStaticMeshComponent* Lamp = Put(TEXT("Lamp"), FTransform(At(2.4, X, FSpark::LampY)));
		const bool bWrong = bHands && B.Wrong > 0;
		const float Glow = Slide(Eyes.Glow[i], bDone || bWrong || Lit == i ? 1.0 : 0.0, 14.f); // softly on and off
		if (Glow > 0.03f)
		{
			Tint(Lamp, bDone ? Green : bWrong ? Red : Amber, 0.3f + (bWrong ? 1.8f : 4.2f) * Glow);
		}
	}
	if (bHands && !bDone)
	{
		const bool bPress = B.Lit > 0 && B.LitLamp >= 0;
		const FVector Grip = bPress ? At(7.6, FSpark::LampX(B.LitLamp), -6.8) : At(B.IsHisTurn() ? 9.2 : 12.0, Work.HX, Work.HY + 2.2);
		PutGlove(Slide(Eyes.Hand, Grip, 30.f), At(0.2, 0.0, 1.0), Elbow);
	}
}

// ---------------------------------------------------------------------------------------------------------- seen, heard, read

FVector ARocketTaskView::PieceAt(const RYRocket::FLogic& Work, int32 Piece) const
{
	using namespace RocketTaskView;
	const RYRocket::FBoardTask& B = *Work.Board;
	switch (Work.MiddleKind())
	{
	case RYRocket::TaskRivets:
	{
		const RYRocket::FRivets& R = static_cast<const RYRocket::FRivets&>(B);
		const int32 I = FMath::Clamp(Piece, 0, B.Num - 1);
		return At(2.0, R.X[I], R.Y[I]);
	}
	case RYRocket::TaskPanel: return At(5.0, Piece == 0 || Piece == 3 ? -21.5 : 21.5, Piece < 2 ? 7.2 : -7.2);
	case RYRocket::TaskSand: return At(2.0, Work.HX, Work.HY);
	case RYRocket::TaskHoist: return At(5.0, -10.0, 6.0);
	case RYRocket::TaskValves: return At(6.0, RYRocket::FValves::WheelX(Piece), RYRocket::FValves::WheelY);
	case RYRocket::TaskStraps: return At(5.0, RYRocket::FStraps::StrapX(Piece), 0.0);
	case RYRocket::TaskCables: return At(3.0, RYRocket::FCables::PlaceX(static_cast<const RYRocket::FCables&>(B).SocketPlace[FMath::Clamp(Piece, 0, B.Num - 1)]), RYRocket::FCables::SocketY);
	case RYRocket::TaskSpark: return At(4.0, RYRocket::FSpark::LampX(FMath::Clamp(Piece, 0, RYRocket::FSpark::Lamps - 1)), RYRocket::FSpark::SwitchY);
	default: return FVector::ZeroVector;
	}
}

void ARocketTaskView::TaskEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const RYRocket::FLogic& Work, FString& OutNote, ERYTactileHudTone& OutTone)
{
	if (!Work.Board || !Prisoner)
	{
		return;
	}
	const ARocketSiteBase* Site = Cast<ARocketSiteBase>(GetOwner());
	const int32 Kind = Work.MiddleKind(), Piece = FMath::FloorToInt32(Event.A);
	const FVector There = ToWorld(PieceAt(Work, Piece)), Front = GetActorForwardVector();
	auto Play = [this, &There](USoundBase* Asset, ERYProcSfx Sfx, float Volume, float Pitch) { URYTactileFX::Sound(this, Asset, Sfx, There, Volume, Pitch); };
	auto Say = [&OutNote, &OutTone](const TCHAR* Text, ERYTactileHudTone Tone)
	{
		OutNote = Text;
		OutTone = Tone;
	};
	USoundBase* const Ratchet = Site ? Site->RatchetSound.Get() : nullptr;
	switch (Event.Id)
	{
	case RYRocket::EvPound:
		Play(nullptr, ERYProcSfx::Thud, 0.55f, 1.25f + 0.35f * static_cast<float>(Event.B)); // higher the flatter it is
		Play(nullptr, ERYProcSfx::Click, 0.7f, 0.75f);
		URYTactileFX::Burst(this, There, Front, FRYBurstParams::Sparks(4));
		URYTactileFX::CameraKick(Prisoner, FVector(0.5f, 0.f, -0.1f), FRotator(-0.15f, 0.f, 0.1f));
		break;
	case RYRocket::EvPiece:
	{
		static const TCHAR* const Words[RYRocket::NumTasks] = { TEXT(""), TEXT(""), TEXT(""), TEXT("Oturdu!"), TEXT("Pim girdi!"), TEXT("Delik kapandı!"), TEXT("Kancada!"), TEXT("Vana ayarlandı!"), TEXT("Kilitlendi!"), TEXT("Takıldı!"), TEXT("Doğru sıra!") };
		Play(nullptr, ERYProcSfx::Click, 0.9f, 0.8f);
		Play(nullptr, ERYProcSfx::Thud, 0.6f, 1.15f);
		if (Kind == RYRocket::TaskValves)
		{
			Play(Site ? Site->FuelOverflowSound.Get() : nullptr, ERYProcSfx::Hiss, 0.4f, 1.3f);
			URYTactileFX::Burst(this, There, FVector::UpVector, RocketTaskView::Whiff(5));
		}
		else if (Kind != RYRocket::TaskSpark)
		{
			URYTactileFX::Burst(this, There, Front, FRYBurstParams::Sparks(5));
		}
		URYTactileFX::CameraKick(Prisoner, FVector(0.8f, 0.f, 0.f), FRotator(0.f, 0.f, -0.4f));
		Say(Words[Kind], ERYTactileHudTone::Good);
		break;
	}
	case RYRocket::EvSlip:
	{
		static const TCHAR* const Words[RYRocket::NumTasks] = { TEXT(""), TEXT(""), TEXT(""), TEXT("Çok erken! Çekiç inince vur."), TEXT("Elinden kaydı! Yavaş kaldır."), TEXT("Kâğıt yırtıldı! Acele etme."), TEXT("Yük kayıyor! Zinciri bırakma."), TEXT("Fazla basınç! Yavaş çevir."),
			TEXT("Kayış attı! Fazla germe."), TEXT("Yanlış yuva! Rengine bak."), TEXT("Yanlış şalter! Tekrar izle.") };
		Play(Site ? Site->BoltStripSound.Get() : nullptr, ERYProcSfx::Crack, 0.8f, 1.1f);
		if (Kind == RYRocket::TaskValves)
		{
			Play(Site ? Site->FuelOverflowSound.Get() : nullptr, ERYProcSfx::Hiss, 1.f, 0.8f);
			URYTactileFX::Burst(this, There, FVector::UpVector, RocketTaskView::Whiff(12));
		}
		else if (Kind == RYRocket::TaskCables || Kind == RYRocket::TaskSpark || Kind == RYRocket::TaskRivets)
		{
			URYTactileFX::Burst(this, There, Front, FRYBurstParams::Sparks(10));
		}
		else
		{
			URYTactileFX::Burst(this, There, Front, RocketTaskView::Grit(FLinearColor(0.42f, 0.26f, 0.16f), 6));
		}
		URYTactileFX::CameraKick(Prisoner, FVector(-1.3f, 0.3f, 0.f), FRotator(0.f, 0.f, 1.f));
		Say(Words[Kind], ERYTactileHudTone::Bad);
		break;
	}
	case RYRocket::EvTick:
		switch (Kind)
		{
		case RYRocket::TaskSand:
			Play(nullptr, ERYProcSfx::Rustle, 0.4f, 0.8f + 0.5f * static_cast<float>(Event.B));
			if (Event.A > 0)
			{
				URYTactileFX::Burst(this, There, (Front + FVector(0.f, 0.f, -0.5f)).GetSafeNormal(), RocketTaskView::Grit(FLinearColor(0.40f, 0.20f, 0.10f), 3));
			}
			break;
		case RYRocket::TaskValves: Play(Ratchet, ERYProcSfx::Ratchet, 0.35f, 0.6f + 0.4f * static_cast<float>(Event.B)); break;
		case RYRocket::TaskStraps: Play(Ratchet, ERYProcSfx::Ratchet, 0.55f, Event.B > 0 ? 0.8f : 1.05f); break;
		default: Play(nullptr, ERYProcSfx::Click, 0.8f, 0.9f + 0.3f * static_cast<float>(Event.B)); break;
		}
		break;
	case RYRocket::EvGrab:
		if (Kind == RYRocket::TaskHoist)
		{
			Play(Ratchet, ERYProcSfx::Ratchet, 0.6f, 0.6f);
			URYTactileFX::CameraKick(Prisoner, FVector(0.f, 0.f, -0.25f));
		}
		else
		{
			Play(nullptr, ERYProcSfx::Click, 0.45f, 0.8f);
		}
		break;
	case RYRocket::EvPhase:
		if (Kind == RYRocket::TaskSand)
		{
			Play(nullptr, ERYProcSfx::Click, 0.8f, 1.1f);
			Say(TEXT("Temiz! Yamayı deliğe koy."), ERYTactileHudTone::Good);
		}
		else
		{
			Say(TEXT("Şimdi sen: aynı sırayla."), ERYTactileHudTone::Neutral);
		}
		break;
	case RYRocket::EvOff:
		Play(nullptr, ERYProcSfx::Click, 0.5f, 0.6f);
		if (Kind == RYRocket::TaskStraps)
		{
			Say(Event.B > 0 ? TEXT("Fazla gergindi, biraz gevşedi.") : TEXT("Daha gevşek, ger."), ERYTactileHudTone::Warn);
		}
		else if (Kind == RYRocket::TaskSand)
		{
			Say(TEXT("Tam deliğin üstüne."), ERYTactileHudTone::Warn);
		}
		break;
	case RYRocket::EvLamp:
		Play(nullptr, ERYProcSfx::Click, 0.35f, 1.f + 0.12f * Piece);
		break;
	default:
		break;
	}
}

void ARocketTaskView::TaskPulse(int32 Kind)
{
	const FVector Where = ToWorld(RocketTaskView::At(3.0, FMath::FRandRange(-20.0, 20.0), FMath::FRandRange(-9.0, 9.0)));
	const FVector Front = GetActorForwardVector();
	const float Pitch = FMath::FRandRange(0.92f, 1.08f);
	const ARocketSiteBase* Site = Cast<ARocketSiteBase>(GetOwner());
	switch (Kind)
	{
	case RYRocket::WorkTap:
		URYTactileFX::Burst(this, Where, Front, FRYBurstParams::Sparks(4));
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Where, 0.7f, 1.4f * Pitch);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Where, 0.7f, 0.75f * Pitch);
		break;
	case RYRocket::WorkScrape:
		URYTactileFX::Burst(this, Where, Front, RocketTaskView::Grit(FLinearColor(0.40f, 0.20f, 0.10f), 4));
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, Where, 0.6f, Pitch);
		break;
	case RYRocket::WorkChain:
		URYTactileFX::Sound(this, Site ? Site->RatchetSound.Get() : nullptr, ERYProcSfx::Ratchet, Where, 0.7f, 0.6f * Pitch);
		break;
	case RYRocket::WorkClick:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Where, 0.7f, Pitch);
		break;
	default:
		break;
	}
}

void ARocketTaskView::TaskHud(const RYRocket::FLogic& Work, FRYTactileHudState& Out, FString& OutStatus)
{
	if (!Work.HasBoard())
	{
		return; // the view is on its way to the next board
	}
	auto Key = [&Out](const TCHAR* Cap, const TCHAR* Text, bool bNow = false) { Out.Controls.Emplace(FText::FromString(Cap), FText::FromString(Text), bNow); };
	const RYRocket::FBoardTask& Task = *Work.Board;
	auto Tally = [&Out, &Task]()
	{
		Out.TallyOf = Task.Num;
		for (int32 i = 0; i < Task.Num; ++i)
		{
			Out.TallyDone += Task.Done[i] >= 1 ? 1 : 0;
		}
	};
	auto Good = [&Out](bool bGood) { Out.StatusTone = bGood ? ERYTactileHudTone::Good : Out.StatusTone; };
	switch (Work.Kind())
	{
	case RYRocket::TaskRivets:
		Tally();
		OutStatus = TEXT("Perçinleri ritimle döv");
		Key(TEXT("Mouse"), TEXT("Perçine git"), static_cast<const RYRocket::FRivets&>(Task).On < 0);
		Key(TEXT("LMB"), TEXT("Çekiç her indiğinde vur"), static_cast<const RYRocket::FRivets&>(Task).On >= 0);
		break;
	case RYRocket::TaskPanel:
	{
		const RYRocket::FPanel& B = static_cast<const RYRocket::FPanel&>(Task);
		Tally();
		const bool bFits = B.FitsNow(Work.Ease());
		OutStatus = bFits ? TEXT("Tam yerinde, tut!") : TEXT("Paneli terazile");
		Good(bFits);
		Key(TEXT("LMB"), TEXT("Sol kenarı tut"), !B.bGrip[0]);
		Key(TEXT("RMB"), TEXT("Sağ kenarı tut"), !B.bGrip[1]);
		Key(TEXT("Mouse"), TEXT("Kaldır, indir"), B.bGrip[0] || B.bGrip[1]);
		break;
	}
	case RYRocket::TaskSand:
	{
		const RYRocket::FSand& B = static_cast<const RYRocket::FSand&>(Task);
		if (B.IsClean())
		{
			OutStatus = TEXT("Yamayı deliğe koy");
			Key(TEXT("Mouse"), TEXT("Deliğin üstüne getir"), true);
			Key(TEXT("LMB"), TEXT("Bastır"));
			break;
		}
		double Sum = 0;
		for (int32 i = 0; i < RYRocket::FSand::Cells; ++i)
		{
			Sum += Task.Done[i];
		}
		OutStatus = FString::Printf(TEXT("Pas %%%d kazındı"), FMath::Min(99, FMath::FloorToInt32(Sum * 100.0 / RYRocket::FSand::Cells)));
		Key(TEXT("LMB"), TEXT("Basılı tut: bastır"), !Work.bDown);
		Key(TEXT("Mouse"), TEXT("Pası ov, acele etme"), Work.bDown);
		break;
	}
	case RYRocket::TaskHoist:
	{
		const RYRocket::FHoist& B = static_cast<const RYRocket::FHoist&>(Task);
		OutStatus = FString::Printf(TEXT("Yük %%%d yukarıda"), FMath::Min(99, FMath::FloorToInt32(B.Height() * 100.0)));
		Key(TEXT("LMB"), TEXT("Sol el çeker"), !B.Arms[0].bGrip && B.Arms[1].bGrip);
		Key(TEXT("RMB"), TEXT("Sağ el çeker"), !B.Arms[1].bGrip && B.Arms[0].bGrip);
		break;
	}
	case RYRocket::TaskValves:
	{
		const RYRocket::FValves& B = static_cast<const RYRocket::FValves&>(Task);
		Tally();
		const bool bGreen = B.Held >= 0 && B.IsGreen(B.Held, Work.Ease());
		OutStatus = bGreen ? TEXT("Yeşilde, bekle") : TEXT("İbreleri yeşile getir");
		Good(bGreen);
		Key(TEXT("LMB"), TEXT("Vanayı tut"), B.Held < 0);
		Key(TEXT("Mouse"), TEXT("Çevir, ibre geriden gelir"), B.Held >= 0);
		break;
	}
	case RYRocket::TaskStraps:
	{
		const RYRocket::FStraps& B = static_cast<const RYRocket::FStraps&>(Task);
		Tally();
		const bool bGreen = B.Held >= 0 && B.IsGreen(B.Held, Work.Ease());
		OutStatus = bGreen ? TEXT("Yeşilde, kilitle!") : TEXT("Kayışları ger");
		Good(bGreen);
		Key(TEXT("LMB"), TEXT("Kolu tut"), B.Held < 0);
		Key(TEXT("Mouse"), TEXT("Yukarı aşağı pompala"), B.Held >= 0 && !bGreen);
		Key(TEXT("RMB"), TEXT("Yeşilde kilitle"), bGreen);
		break;
	}
	case RYRocket::TaskCables:
		Tally();
		OutStatus = TEXT("Her fişi kendi rengine tak");
		Key(TEXT("LMB"), TEXT("Basılı tut: fişi al"), static_cast<const RYRocket::FCables&>(Task).Held < 0);
		Key(TEXT("Mouse"), TEXT("Yuvasına götür, bırak"), static_cast<const RYRocket::FCables&>(Task).Held >= 0);
		break;
	case RYRocket::TaskSpark:
	{
		const RYRocket::FSpark& B = static_cast<const RYRocket::FSpark&>(Task);
		Tally();
		OutStatus = B.IsHisTurn() ? TEXT("Aynı sırayla bas") : TEXT("Sırayı izle");
		Key(TEXT("LMB"), TEXT("Şaltere bas"), B.IsHisTurn());
		Key(TEXT("RMB"), TEXT("Tekrar göster"));
		break;
	}
	default:
		break;
	}
}
